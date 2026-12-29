# SPDX-License-Identifier: MIT
"""Offline D6 reconciliation. Never launches a producer or changes a recording."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "evidence"
END = 1_300_000_000
RESET = 300_000_000
AGE = 45_000_001
CASES = ("healthy", "pause", "exit", "back", "forward", "uncertain", "revoke")
POLICIES = ("owner", "deadline")
fixture = next(x for x in map(json.loads, (ROOT/"guard-linux.jsonl").read_text().splitlines())
               if x["policy"] == "owner" and x["child"]["wake"] == "ordinary")
source = {(topic, value[0]): value for kind, topic, _, value, _, _ in fixture["writes"]
          if kind == "paint"}
if not __debug__ or len(source) != 47:
    raise RuntimeError("use normal Python and the frozen D5 fixture")


def calibration(row):
    # Child time minus epoch uses the midpoint of the first intersection.
    # Map the reported stall strictly inside the envelope from both endpoints.
    assert len(row["clock_ns"]) == 2
    margins = []
    for i, group in enumerate(row["clock_ns"]):
        assert len(group) == (1 if i == 0 and row["case"] == "exit" else 2)
        intervals = []
        for batch in group:
            assert len(batch) == 8
            lo, hi = max(a for a, b in batch), min(b for a, b in batch)
            assert lo <= hi
            intervals.append((lo, hi))
        center = sum(intervals[0])//2
        margins.append(max(abs(x-center) for pair in intervals for x in pair))
    return margins


def authority(r):
    states = r["states"]
    opens = [t for t, g, state, why, *_ in states if why == "open"]
    assert [g for t, g, state, why, *_ in states if why == "open"] == [1, 2]
    assert 0 <= opens[0] < RESET <= opens[1] < END
    assert all(a[0] <= b[0] for a, b in zip(states, states[1:]))
    assert r["exit_codes"] == ([7, 0] if r["case"] == "exit" else [0, 0])
    why = {"exit":"disconnect", "revoke":"R", "back":"F", "forward":"F",
           "uncertain":"F"}.get(r["case"], "end")
    assert states[1][3] == why and states[-1][1:] == [2, "revoked", "end"]
    if why in ("disconnect", "F"):
        assert states[1][2] == "unknown"
    else:
        assert states[1][2] == "revoked"
    if why == "F":
        ref, lo, hi = states[1][4:]
        assert (lo-ref, hi-ref) == {"back":(-100000000,)*2, "forward":(100000000,)*2,
                                   "uncertain":(-75000000,75000000)}[r["case"]]
    inactive = {"unknown":0, "revoked":0}
    decisions = r["decisions"]
    for i, (start, gen, state, reason, *_) in enumerate(states):
        if state == "active":
            continue
        stop = states[i+1][0] if i+1 < len(states) else END
        inactive[state] += max(0, min(stop, END)-start)
        assert not any(start < d[0] < stop and d[4] == "accept" for d in decisions)
    second = [d[1:] for d in decisions if d[0] >= opens[1]]
    assert second[:3] == [[1,"t",1,"generation"], [2,"t",1,"prior_capture"], [2,"t",1,"nonlive"]]
    assert all(d[4] != "unknown" for d in decisions)
    accepted = [(g, k, n, at) for at, g, k, n, result in decisions if result == "accept"]
    assert any(g == 2 for g, k, n, at in accepted)
    assert len({(k,n) for _,k,n,_ in accepted}) == len(accepted)
    for g, k, n, at in accepted:
        _, stamp, due, _ = source[k,n]
        assert opens[g-1] <= stamp <= at < due == stamp+AGE
    assert [(k,n) for g,k,n,at in accepted] == [(k,v[0]) for _,k,_,v,_,_ in r["writes"] if v]
    return inactive, {1:states[1][0], 2:states[-1][0]}, len(accepted)


def measure(r):
    assert r["usage"] == "diagnostic_replay_only" and not r["release"] and r["final"] == "closed"
    margins = calibration(r)
    inactive, ended, paints = authority(r)
    samples = r["samples"]
    assert len(samples) >= 2 and all(a[1] <= b[0] for a,b in zip(samples,samples[1:]))
    gap = max(b[1]-a[0] for a,b in zip(samples,samples[1:]))
    assert bool(r["block"]) == (r["case"] == "pause")
    valid = stale = blank = unauthorized = retired = late = timely = worst = 0
    stale_reads = empty_reads = superseded = early = 0
    if r["block"]:
        resume = r["block"][1] - margins[0]
        for at, gen, topic, seq, result in r["decisions"]:
            if result == "accept" and gen == 1 and at >= resume:
                superseded += int(any(op == "paint" and k == topic and v[0] > seq and a <= resume
                                      for op,k,_,v,a,_ in fixture["writes"]))
    for ix, k in enumerate(("t","h")):
        prior = None
        start = 0
        spans = {}
        for kind, topic, old, value, a, b in r["writes"]:
            if topic != k:
                continue
            assert start <= a <= b and old == (prior[0] if prior else 0)
            stop = min(a, END)
            if prior:
                n, stamp, due, _ = prior
                spans[n][2:] = [a,b]
                auth_end = ended[1 if stamp < RESET else 2]
                valid += max(0, min(stop, due, auth_end)-start)
                stale += max(0, stop-max(due,start))
                unauthorized += max(0, min(stop,due)-max(start,auth_end))
                if not value or b > due:
                    retired += 1
                    early += int(b <= due and auth_end <= a)
                    timely += int(b <= due)
                    late += int(a > due)
                    worst = max(worst, b-due)
            else:
                blank += max(0, stop-start)
            if value:
                assert kind == "paint" and value == source[k,value[0]] and value[1] <= a
                spans[value[0]] = [a,b,None,None]
            prior, start = value, b
        assert prior is None
        blank += max(0, END-start)
        for lo, hi, t, h in samples:
            assert lo <= hi
            n = (t,h)[ix]
            if n:
                a,_,_,b = spans[n]
                assert a <= hi and b >= lo
            else:
                assert not any(on < lo and off > hi for _,on,off,_ in spans.values())
            if r["block"]:
                left, right = r["block"]
                assert right-left >= 160000000
                if lo > max(left+margins[0], 40000000+AGE) and hi < right-margins[0]:
                    if n:
                        assert n == 1
                        stale_reads += 1
                    else:
                        empty_reads += 1
    unclassified = 2*END-valid-stale-blank-unauthorized
    assert unclassified >= 0
    return dict(superseded=superseded, early=early, paints=paints, not_painted=47-paints, retired=retired, timely=timely, late=late,
                ambiguous=retired-timely-late, worst=worst, valid=valid, stale=stale, blank=blank,
                unauthorized=unauthorized, unclassified=unclassified, unknown=inactive["unknown"],
                revoked=inactive["revoked"], gap=gap, offset_error=max(margins),
                stale_reads=stale_reads, empty_reads=empty_reads, ipc=sum(r["ipc_B"].values()))


def rows():
    for system in ("windows","linux"):
        path = ROOT/f"supervisor-{system}.jsonl"
        records = list(map(json.loads, path.read_text(encoding="utf8").splitlines()))
        assert len(records) == 14
        assert {(r["case"],r["policy"]) for r in records} == {(c,p) for c in CASES for p in POLICIES}
        for r in records:
            yield dict(system=system, case=r["case"], policy=r["policy"], **measure(r))


if __name__ == "__main__":
    for result in rows():
        print(json.dumps(result, separators=(",",":")))
