# SPDX-License-Identifier: MIT
"""Independent RHA1 verifier. Fixed reference evidence plus bounded JSON stdin only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

PIN = "6427fe375f33aaa4af317f45135704e2f4cef58057d51e45ce9cca5a6130c81c"


def check(condition):
    if not condition:
        raise ValueError("mismatch")


def verify(raw):
    check(len(raw) <= 32768)
    report = json.loads(raw)
    source = Path(__file__).resolve().parents[1]/"evidence"/"room-pair.jsonl"
    check(source.resolve() == source and source.is_file())
    with source.open("rb") as f:
        data = f.read(8193)
    check(sha256(data).hexdigest() == PIN)
    cases = [json.loads(line) for line in data.splitlines()]
    request, b = report["requested"], report["budget"]
    check(request in (None, "hold-v1"))
    check(set(b) == {"extra_bytes","clock_ns","max_mc","max_mrh","verified_pct"})
    check(all(type(x) is int and 0 <= x <= 10**9 for x in b.values()) and b["verified_pct"] <= 100)
    peak = max(row["stored"][3] for row in cases)
    failures = ["no_calibrated_interval"]
    if b["extra_bytes"] < peak:
        failures.append("extra_bytes")
    if b["clock_ns"] < 200000:
        failures.append("clock_budget")
    quality = {}
    times = []
    slots = []
    for case in cases:
        name = case["case"]
        values = [21000,45000,21100,21200,45100,21300,21400,45200,21500]
        if name == "step":
            values[3:] = [23200,48100,23300,23400,48200,23500]
        if name == "noise":
            values = [21000,45000,21450,20950,44600,21600,21100,45600,21750]
        for row in case["scores"]:
            i, j = row["source"], row["target"]
            t = [0,0,10,20,20,30,40,40,50][i]*1000000
            target = [0,0,10,20,20,30,40,40,50][j]*1000000+2000000
            late = name == "late_map" and i < 3
            missing = i == 5 or (i == 3 and name == "unknown_time")
            state = ("cancelled" if i == 4 else "map_unavailable" if late else
                     "clock_budget" if b["clock_ns"] < 200000 else
                     "visibility_unknown" if missing else "time_eligible")
            times.append(dict(case=name, source=i, capture=t, cancelled=i==4, issue=t+4000000,
                              map_ready=14000001 if name=="late_map" else 0,
                              source_visible=t+(8000000 if i==5 else 1000000),
                              reader_visible=None if missing or i==4 else t+3250000,
                              status=state, target=target, expiry=target+2000000))
            estimate = None if late or missing or i==4 else values[i]
            check(row["truth"] == values[j] and row["hold"] == estimate)
            slots.append(row)
    for kind, unit, limit in [(1,"mC",b["max_mc"]), (2,"m%RH",b["max_mrh"])]:
        group = [r for r in slots if r["kind"] == kind]
        active = [r for r in group if r["hold"] is not None]
        errors = [abs(r["hold"]-r["truth"]) for r in active]
        n = sum(r["measurement"] is not None for r in active)
        quality[unit] = dict(slots=len(group), issued=len(active), verified=n,
                             worst=max(errors), absoluteSum=sum(errors), baselineSum=sum(errors))
        if max(errors) > limit:
            failures.append(unit+"/error")
        if n == 0 or n*100 < b["verified_pct"]*len(group):
            failures.append(unit+"/coverage")
        failures.append(unit+"/no_gain")
    expected = dict(schema="RHA1", source=PIN, scope="RCP1-offline", requested=request,
                    candidate=dict(model="hold-v1", baseline="last-visible-v1",
                                   clock_error_ns=200000, calibration=None),
                    budget=b, peakExtra=peak, quality=quality, timeChecks=times,
                    measured=sum(r["measurement"] is not None for r in slots),
                    unknownClassifications=sum(c["unknownAck"] for c in cases),
                    processing="unknown", retry=False, selected="ordinary", hintsEmitted=0,
                    assessment="abstain" if request else "disabled", reasons=failures)
    check(raw.rstrip(b"\r\n") == json.dumps(expected, sort_keys=True, separators=(",",":")).encode())
    return expected["assessment"]


if __name__ == "__main__":
    try:
        print("RHA1 verified", verify(sys.stdin.buffer.read(32769)))
    except (ValueError, KeyError, TypeError, OSError, RecursionError):
        sys.exit("RHA1 rejected")
