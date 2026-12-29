# SPDX-License-Identifier: MIT
"""RCP1. Fixed synthetic replay only. No clock or ROS dependencies outside the lab."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.mcp_bundle import fixture
from tools.room_time import Clock, Mapping
from tools.room_envelope import Record
from tools.rove_node import history, decode

CASES = ("reference", "step", "noise", "late_map", "unknown_time", "no_ack")
SLOTS = ((0,2), (1,4), (2,3), (3,5), (4,7), (5,6), (6,8))


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"))+"\n").encode()


def scenario(name):
    lines = fixture(True).splitlines(keepends=True)[1:-1]
    for i, line in enumerate(lines):
        r = decode(line)
        k, n = r["kind"], r["seq"]
        delta = 0
        if name == "step":
            delta = 2000 if k == 1 and n >= 3 else 3000 if k == 2 and n >= 2 else 0
        if name == "noise":
            delta = {1:[0,350,-250,300,-300,250], 2:[0,-500,400]}[k][n-1]
        lines[i] = line.rsplit(b" ", 1)[0]+b" "+str(r["value"]+delta).encode()+b"\n"
    body = b"".join(lines)
    raw = b"RN1-HISTORY\n"+body+b"END "+sha256(body).hexdigest().encode()+b"\n"
    if name not in ("step", "noise"):
        assert raw == fixture(True)
    rows = list(history(raw.splitlines(keepends=True)))
    config = dict(schema="RCP1", case=name, archive=sha256(raw).hexdigest(),
                  mapAt=14000001 if name == "late_map" else 0, offset=2000000, error=200000,
                  cancel=4, unknown=3 if name == "unknown_time" else None,
                  noAck=list(range(9)) if name == "no_ack" else [2])
    return raw, rows, config


def available(i, row, cfg):
    if i in (cfg["cancel"], cfg["unknown"]):
        return None
    return row["visible"]+2250000


def plain(i, row, cfg, cutoff, inclusive):
    # Independent plain subscription. No dependency on Clock or forecast results.
    seen = available(i, row, cfg)
    limit = cutoff if inclusive else cutoff-1
    if seen is None or seen > limit or cfg["mapAt"] > limit:
        return None
    if seen < row["visible"]+2200000 or cutoff >= row["capture"]+9800000:
        return None
    return row["value"]


class Single:
    """Only one already disclosed, RN1-validated line. No future rows or archive digest."""
    replay = b"RCP1-fixed-trial"

    def __init__(self, line):
        self.line = line

    def decode(self, packet):
        assert packet == self.line
        r = decode(packet)
        return Record(1, 1, r["kind"], r["seq"], r["capture"], r["visible"], r["value"])


def preview(line, seen, mapped, tick, target, expiry):
    # One isolated window per decision. No continuous screen or revocation claim.
    if line is None:
        return dict(status="abstain", hint=None)
    adapter = Single(line)
    clock = Clock(adapter)
    event = clock.decide(line, Mapping(adapter.replay) if mapped else None, seen, tick, hints=True)
    k = decode(line)["kind"]
    assert clock.display(k, target) == event["hint"]
    assert clock.display(k, expiry) is None and clock.display(k, expiry+1) is None
    assert clock.decide(line, None, None, expiry+1, hints=True)["status"] == "duplicate"
    return event


def evaluate(name, enhanced):
    raw, rows, cfg = scenario(name)
    lines = raw.splitlines(keepends=True)[1:-1]
    ledger, trace = [], []
    for i, r in enumerate(rows):
        seen = available(i, r, cfg)
        ledger.append(dict(index=i, seen=seen, cancelled=i==4,
                           classification="unknown" if seen is None or i in cfg["noAck"] else "confirmed"))
    for i, j in SLOTS:
        source = rows[i]
        tick = source["capture"]+4000000
        target = source["capture"]+(10000000 if source["kind"] == 1 else 20000000)
        upper, expiry = target+2200000, target+4000000
        seen = available(i, source, cfg)
        disclosed = seen is not None and seen <= tick
        if enhanced:
            event = preview(lines[i] if disclosed else None, seen if disclosed else None,
                            cfg["mapAt"] <= tick, tick, upper, expiry)
        else:
            shadow = plain(i, source, cfg, tick, True)
        # Target truth enters only after freezing the issue decision.
        nxt = rows[j]
        assert nxt["capture"] == target and nxt["kind"] == source["kind"]
        at = available(j, nxt, cfg)
        assert plain(i, source, cfg, upper, True) is None
        assert plain(j, nxt, cfg, upper, True) is None
        if enhanced:
            # Independent check on the opt-in observation branch at the deadline.
            current = (at is not None and nxt["visible"]+cfg["offset"]+cfg["error"] <= at
                       and max(cfg["mapAt"], at) < expiry
                       and expiry-(target+cfg["offset"]-cfg["error"]) < 8000000)
            measured = nxt["value"] if current else None
            hint = event["hint"]
            if hint:
                assert hint["targetBounds"] == [target+1800000, upper] and hint["expiry"] == expiry
                end = ("corrected" if current else "cancelled" if j==4 else
                       "unresolved" if at is None else "expired_history")
                event.update(outcome=end, residual=None if at is None else nxt["value"]-hint["estimate"])
            event.update(pair=[i,j], targetUpper=upper, expires=expiry, issuedAt=tick)
            trace.append(event)
        else:
            measured = plain(j, nxt, cfg, expiry, False)
            trace.append(shadow)
        ledger[j].update(deadline=expiry, measurement=measured,
                         arrivalAtDeadline=at==expiry)
    parts = [raw, encode(cfg), encode(ledger)]
    if enhanced:
        parts.append(encode(trace))
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as folder:
        for n, part in enumerate(parts):
            path = Path(folder)/str(n)
            assert path.write_bytes(part) == len(part)
            saved = path.read_bytes()
            assert saved == part
            if n == 0:
                assert list(history(saved.splitlines(keepends=True))) == rows
    return rows, ledger, trace, [len(p) for p in parts]


def compare(name):
    rows, ordinary, shadow, cost = evaluate(name, False)
    other, ledger, trail, extra = evaluate(name, True)
    assert rows == other and ledger == ordinary and extra[:3] == cost
    scores = []
    for (i,j), expected, event in zip(SLOTS, shadow, trail):
        estimate = event["hint"]["estimate"] if event["hint"] else None
        assert estimate == expected
        scores.append(dict(source=i, target=j, kind=rows[i]["kind"], hold=estimate,
                           truth=rows[j]["value"], status=event.get("outcome", event["status"]),
                           offlineAbs=None if estimate is None else abs(estimate-rows[j]["value"]),
                           measurement=ledger[j]["measurement"], ack=ledger[j]["classification"]))
    return dict(case=name, observed=len(rows), stored=extra, ordinary=sum(cost), optional=sum(extra),
                unknownAck=sum(e["classification"]=="unknown" for e in ledger),
                atDeadline=sum(e.get("arrivalAtDeadline",False) for e in ledger), scores=scores)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    from tools.room_time import replay
    _, report = replay(fixture(True), "01"*16, "02"*16, evidence=True, hints=True)
    reference = json.loads(report)["events"]
    _, _, trail, _ = evaluate("reference", True)
    assert [reference[i]["hint"] for i,j in SLOTS] == [e["hint"] for e in trail]
    _, rows, cfg = scenario("reference")
    cfg["mapAt"] = 14000000
    assert plain(2, rows[2], cfg, 14000000, False) is None
    assert plain(2, rows[2], cfg, 14000000, True) == 21100
    results = [compare(name) for name in CASES]
    assert results[0]["scores"][:2] != results[1]["scores"][:2]
    assert [r["scores"][2]["hold"] for r in results[:2]] == [21100,21100]
    assert [s["hold"] for s in results[0]["scores"]] == [s["hold"] for s in results[-1]["scores"]]
    for result in results:
        print(encode(result).decode().strip())
