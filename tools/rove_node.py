# SPDX-License-Identifier: MIT
"""RN1 trusted local pipe. All event times are simulation ns."""
from dataclasses import dataclass
import hashlib
import json
import sys

MAGIC = b"RN1-HISTORY\n"
MS = 1_000_000
FIELDS = {1: ("mC", -273150, 100000), 2: ("m%RH", 0, 100000),
          3: ("batch", 0, 2147483647)}


@dataclass(frozen=True)
class Intent:
    age: int = 8 * MS
    delta: int = 0
    model: str = ""
    predict: object = None
    horizon: int = 10 * MS
    grace: int = 4 * MS


def decode(line):
    if not isinstance(line, bytes) or len(line) > 128 or not line.endswith(b"\n"):
        raise ValueError("invalid RN1 frame")
    parts = line[:-1].split(b" ")
    if len(parts) != 7 or parts[:2] != [b"RN1", b"lab"]:
        raise ValueError("RN1 source or schema mismatch")
    k, seq, capture, visible, value = map(int, parts[2:])
    if line != f"RN1 lab {k} {seq} {capture} {visible} {value}\n".encode():
        raise ValueError("noncanonical RN1")
    if k not in FIELDS or not 0 < seq < 2**63 or not 0 <= capture <= visible < 2**63:
        raise ValueError("bad kind, sequence or clock")
    unit, low, high = FIELDS[k]
    if not low <= value <= high:
        raise ValueError("value outside schema")
    return dict(kind=k, seq=seq, capture=capture, visible=visible, value=value, unit=unit)


class Node:
    """One session, single writer. Keep at most one pending hint per field."""
    def __init__(self, intents):
        self.intents = dict(intents)
        for k, i in self.intents.items():
            if (type(k) is not int or k not in FIELDS or not isinstance(i, Intent)
                    or any(type(x) is not int or not 0 < x <= 10**12
                           for x in (i.age, i.horizon, i.grace))
                    or type(i.delta) is not int or i.delta < 0
                    or type(i.model) is not str or len(i.model) > 48
                    or (i.predict is not None and
                        (not callable(i.predict) or k == 3 or not i.model))
                    or (i.predict is None and i.model)):
                raise ValueError("invalid intent")
        self.now = 0
        self.last, self.sent, self.pending = {}, {}, {}
        self.closed = False
        self.model_busy = False

    def event(self, event, **data):
        return dict(schema="RN1", source="lab", event=event, at=self.now, **data)

    def advance(self, now):
        if self.model_busy:
            raise ValueError("recursive clock or feed")
        if self.closed or type(now) is not int or not self.now <= now < 2**63:
            self.closed = True
            self.pending.clear()
            raise ValueError("closed or clock regression, start a new session")
        self.now = now
        return [self.event("invalid", reason="expiry", **self.pending.pop(k))
                for k, p in list(self.pending.items()) if p["expiry"] <= now]

    def revoke(self, k):
        if self.closed or k not in self.intents:
            raise ValueError("inactive subscription")
        del self.intents[k]
        self.pending.pop(k, None)
        return self.event("revoked", kind=k)

    def close(self, reason='disconnect'):
        events = [self.event("invalid", reason=reason, **p)
                  for p in self.pending.values()]
        self.pending.clear()
        self.closed = True
        return events

    def feed(self, line):
        m = decode(line)
        k, t, value = m["kind"], m["capture"], m["value"]
        seq, stamp = self.last.get(k, (0, -1))
        if m["seq"] != seq + 1 or t <= stamp:
            raise ValueError("gap, duplicate or old capture")
        events = self.advance(m["visible"])
        self.last[k] = m["seq"], t
        i = self.intents.get(k)
        if not i:
            return events
        live = self.now - t < i.age
        events.append(self.event("measurement" if live else "late", **m))
        if live and i.delta and (k not in self.sent or abs(value-self.sent[k]) >= i.delta):
            self.sent[k] = value
            events.append(self.event("notify", reason="delta", **m))
        p = self.pending.get(k)
        if p and t >= p["target"]:
            del self.pending[k]
            if live and t == p["target"]:
                events.append(self.event("correction", actual_seq=m["seq"],
                                         error=value-p["estimate"], **p))
            else:
                events.append(self.event("invalid", reason="late" if not live else "gap", **p))
        target = t + i.horizon
        if live and i.predict is not None and k not in self.pending and self.now < target:
            try:
                self.model_busy = True
                try:
                    estimate, radius = i.predict(value)
                finally:
                    self.model_busy = False
                if (type(estimate) is not int or type(radius) is not int or
                        not 0 <= radius <= 2**31 or target+i.grace >= 2**63 or
                        not FIELDS[k][1] <= estimate <= FIELDS[k][2]):
                    raise ValueError("model range")
            except Exception:
                if self.closed or k not in self.intents:
                    return events
                events.append(self.event("invalid", reason="model", kind=k, seq=m["seq"]))
            else:
                if self.closed or k not in self.intents:
                    return events
                hint = dict(kind=k, seq=m["seq"], capture=t, issue=self.now,
                            target=target, expiry=target+i.grace, model=i.model,
                            estimate=estimate, radius=radius, unit=m["unit"])
                self.pending[k] = hint
                events.append(self.event("hint", **hint))
        return events


def lab(assist=False):
    return Node({1: Intent(delta=500, model="hold/1", predict=lambda v: (v, 50))
                 if assist else Intent(delta=500), 2: Intent(delta=400), 3: Intent()})


def encode(event):
    return (json.dumps(event, separators=(",", ":"), allow_nan=False)+"\n").encode()


class Recorder:
    def __init__(self, stream):
        self.stream = stream
        self.digest = hashlib.sha256()
        self.stream.write(MAGIC)

    def append(self, raw):
        self.stream.write(raw)
        self.digest.update(raw)

    def finish(self):
        self.stream.write(b"END "+self.digest.hexdigest().encode()+b"\n")


def history(lines):
    # Rows are provisional until the iterator reaches its verified end.
    lines = iter(lines)
    if next(lines, None) != MAGIC:
        raise ValueError("expected RN1 history header")
    check = Node({})
    digest = hashlib.sha256()
    for line in lines:
        if line.startswith(b"END "):
            if line != b"END "+digest.hexdigest().encode()+b"\n" or next(lines, None) is not None:
                raise ValueError("archive digest or trailing bytes")
            return
        check.feed(line)
        digest.update(line)
        yield dict(schema="RN1", source="lab", event="history", **decode(line))
    raise ValueError("incomplete archive")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--assist", action="store_true")
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--record", metavar="NEW_FILE")
    args = parser.parse_args()
    if args.history and (args.assist or args.record):
        parser.error("history cannot request hints or record")
    from contextlib import nullcontext
    node = lab(args.assist)
    reason = "disconnect"
    try:
        with (open(args.record, "xb") if args.record else nullcontext()) as archive:
            lines = iter(lambda: sys.stdin.buffer.readline(129), b"")
            if args.history:
                for item in history(lines):
                    sys.stdout.buffer.write(encode(item))
            else:
                writer = Recorder(archive) if archive else None
                for raw in lines:
                    items = node.feed(raw)
                    if writer:
                        writer.append(raw)
                    for item in items:
                        sys.stdout.buffer.write(encode(item))
                    sys.stdout.buffer.flush()
                if writer:
                    writer.finish()
    except (ValueError, OSError) as exc:
        reason = "fault"
        sys.exit(f"RN1 rejected: {exc}")
    finally:
        for item in node.close(reason):
            sys.stdout.buffer.write(encode(item))
