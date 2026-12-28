# SPDX-License-Identifier: MIT
"""RFC 002 local experiment. No transport, device or control entry points."""
from dataclasses import dataclass, asdict
import json
import math

FIELDS = ("celsius", "rh")
POLICIES = ("periodic", "delta", "area", "predictive", "adaptive")
STEP = 100000
SOURCE = "room.sim"


def encode(event):
    return (json.dumps(event, allow_nan=False, separators=(",", ":"), sort_keys=True)+"\n").encode()


def decode(line):
    event = json.loads(line)
    if (type(event) is not dict or type(event.get("v")) is not int or event["v"] != 1 or event.get("kind") not in
            ("observation", "request", "prediction", "correction") or encode(event) != line):
        raise ValueError("event version or encoding")
    return event


@dataclass(frozen=True)
class Demand:
    policy: str = "periodic"
    fields: tuple = FIELDS
    freshness: int = 350000
    tolerance: tuple = (0.25, 1.5)
    events: int = 4
    budget: int = 2048
    predict: bool = False


class Dashboard:
    """One trusted owner. Both grant and request must permit speculative display."""
    def __init__(self, demand=Demand(), *, grant=FIELDS, allow_prediction=False, generation=1):
        d = demand
        if (d.policy not in POLICIES+("passive",) or type(d.fields) is not tuple or not d.fields
                or len(set(d.fields)) != len(d.fields) or not set(d.fields) <= set(grant) <= set(FIELDS)
                or type(d.tolerance) is not tuple or len(d.tolerance) != len(d.fields)
                or any(type(x) not in (int, float) or not math.isfinite(x) or x <= 0 for x in d.tolerance)
                or type(d.predict) is not bool or type(allow_prediction) is not bool
                or any(type(x) is not int or x < 1 for x in (generation,d.freshness,d.events,d.budget))
                or d.events > 4 or d.budget > 2048):
            raise ValueError("demand")
        self.d = d
        self.generation = generation
        self.active = True
        self.watermark = (0,-1)
        self.predict = d.predict and allow_prediction and d.policy in ("predictive", "adaptive")
        self.last = self.previous = self.cache = None
        self.clock = self.cool = self.used = self.sent = 0
        self.area = [0.0]*len(d.fields)
        self.log = []
        if not self._emit("request", op="subscribe", demand=asdict(d), permitted=self.predict):
            raise ValueError("subscription exceeds budget")

    def _emit(self, kind, **values):
        line = encode(dict(kind=kind, v=1, generation=self.generation, **values))
        if self.used >= self.d.events or self.sent+len(line) > self.d.budget:
            return None
        self.used += 1
        self.sent += len(line)
        self.log.append(line)
        return decode(line)

    def revoke(self):
        if self.active:
            self.active = False
            self.invalidate("revoked")
            self.last = self.previous = self.cache = None
            self._emit("request", op="revoke")

    def advance(self, now):
        if type(now) is not int or now < self.clock:
            self.revoke()
            raise ValueError("clock rollback")
        self.clock = now
        if self.cache and now >= self.cache["expiry"]:
            self.invalidate("expired")

    def invalidate(self, reason):
        if self.cache:
            old, self.cache = self.cache, None
            self._emit("correction", op="invalidate", reason=reason, source=SOURCE,
                       seq=old["seq"], target=old["target"], issue=self.clock)

    def view(self, now):
        self.advance(now)
        h = self.cache
        if self.active and h and h["visible"] <= now and h["target"] <= now < h["expiry"]:
            return "prediction", tuple(h["estimate"])
        if (self.active and self.last and self.last["visible"] <= now
                and now-self.last["capture"] <= self.d.freshness):
            return "held", tuple(self.last["values"])
        return "unavailable", None

    def tick(self, event, issue, *, final=False, requested=False):
        self.used = self.sent = 0
        self.advance(issue)
        if not self.active:
            return
        if event is None:
            self.cool = max(0,self.cool-1)
            self.invalidate("missing")
            self.previous = None
            self.area = [0.0]*len(self.area)
            return
        if (not isinstance(event,dict) or not all(type(event.get(k)) is int for k in
                ("seq","capture","raw","receive","visible")) or event["seq"] <= 0
                or min(event["capture"],event["raw"]) < 0
                or any(type(event.get(f)) not in (int,float) or not math.isfinite(event[f])
                       for f in self.d.fields)
                or event.get("kind") != "observation" or type(event) is not dict or type(event.get("v")) is not int
                or event["v"] != 1 or event.get("source") != SOURCE
                or not event["capture"] <= event["receive"] <= event["visible"] <= issue):
            self.revoke()
            raise ValueError("unavailable observation")
        seq, t = event["seq"], event["capture"]
        x = tuple(event[f] for f in self.d.fields)
        if seq <= self.watermark[0] or t <= self.watermark[1]:
            self.revoke()
            raise ValueError("out of order")
        self.watermark = (seq,t)
        p = self.previous
        adjacent = bool(p and seq == p[0]+1 and t-p[1] == STEP)
        exact = adjacent and event["raw"]-p[2] == STEP
        tol = self.d.tolerance
        miss = False
        if self.cache:
            h = self.cache
            if not exact or t != h["target"] or seq != h["seq"]+1:
                self.invalidate("cadence")
            else:
                self.cache = None
                residual = [a-b for a,b in zip(x,h["estimate"])]
                miss = any(abs(a)>b for a,b in zip(residual,tol))
                self._emit("correction", op="resolve", source=SOURCE, seq=h["seq"],
                           target=t, actual=seq, residual=residual, miss=miss, issue=issue)
                if miss and self.d.policy == "adaptive":
                    self.cool = 5
        if final:
            return
        notify = (not self.last or not adjacent or seq-self.last["seq"] >= 3
                  or self.d.policy == "periodic" or miss)
        if not notify:
            for j,(a,b,limit) in enumerate(zip(x,self.last["values"],tol)):
                if self.d.policy == "area":
                    self.area[j] += ((p[3][j]-b)+(a-b))*0.05
                    notify |= abs(self.area[j]) > 0.15*limit
                else:
                    notify |= abs(a-b) > limit
        if self.d.policy == "passive":
            notify = requested is True
        if notify:
            self.last = self._emit("request", op="notice", source=SOURCE, seq=seq,
                                   capture=t, visible=issue+1000, fields=self.d.fields, values=x)
            self.area = [0.0]*len(self.area)
        if (self.predict and exact and not self.cool and self.last
                and issue+1000 <= t+STEP and self.d.freshness >= STEP):
            # Only a local candidate until publication fits the authorized budget.
            estimate = [a+(a-b) for a,b in zip(x,p[3])]
            self.cache = self._emit("prediction", source=SOURCE, seq=seq, source_visible=event["visible"],
                                    issue=issue, visible=issue+1000, target=t+STEP,
                                    expiry=t+STEP+45000, model="linear/1", fields=self.d.fields,
                                    estimate=estimate, interval=[[a-b,a+b] for a,b in zip(estimate,tol)])
        self.previous = (seq,t,event["raw"],x)
        self.cool = max(0,self.cool-1)
