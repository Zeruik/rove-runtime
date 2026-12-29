# SPDX-License-Identifier: MIT
"""D6 repair checks. Original ledger stays frozen."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from supervision import AGE, Grant, newer_ready, trace, trial

if not __debug__:
    raise RuntimeError("assertions required")

sys.path.insert(0, str(Path(__file__).resolve().parent))
from supervision_ledger import ROOT, measure

schedule = trace()
repairs = list(map(json.loads, (ROOT/"d6-repair.jsonl").read_text().splitlines()))
assert [r["policy"] for r in repairs] == ["owner","deadline"]*2
for row in repairs:
    result = measure(row)
    assert row["case"] == "pause" and result["superseded"] == 0
    assert result["paints"] == 42 and result["late"] == result["retired"] == 17
    assert [n for _,g,k,n,d in row["decisions"]
            if g == 1 and k == "t" and d == "accept"] == [1,9]
    print(row["policy"], result)
for path in sorted((Path(__file__).resolve().parents[1]/"evidence").glob("supervisor-*.jsonl")):
    found = []
    for row in map(json.loads, path.read_text().splitlines()):
        if row["case"] == "pause":
            at = row["block"][1]
            found += [n for _,g,k,n,d in row["decisions"] if g == 1 and d == "accept"
                      and n > 1 and newer_ready(schedule,k,n,at)]
    assert sorted(found) == ([7,8,8] if "windows" in path.name else [7,7,8,8])
assert newer_ready(schedule, "t", 8, 200270670)
assert not newer_ready(schedule, "t", 8, 200270669)
assert not newer_ready(schedule, "h", 3, 200270670)
for args in ((99,99,99), (199,195,220), (201,194,221), (201,196,219)):
    g = Grant()
    assert g.open(1,100)
    if args[0] != 99:
        assert g.validate_mapping(200,195,220) == "active"
    assert g.validate_mapping(*args) == "unknown"
    assert g.check(1,"t",1,220,220+AGE,220,220) == "unknown"
g = Grant()
assert g.open(1,100)
assert g.validate_mapping(200,200,200) == "active"
g.drop()
assert not g.open(2,150) and g.open(2,201)
assert g.check(2,"h",1,201,201+AGE,202,202+AGE) == "unknown"

if __name__ == "__main__" and sys.argv[1:] == ["--live"]:
    for policy in ("owner","deadline"):
        row = trial("pause", policy)
        print(json.dumps(row,separators=(",",":"),allow_nan=False), flush=True)
        assert row["exit_codes"] == [0,0] and row["final"] == "closed"
        assert row["block"][1] >= 200270670
        frames = [(at,k,n) for at,g,k,n,d in row["decisions"] if d == "accept"]
        assert all(not newer_ready(schedule,k,n,at) for at,k,n in frames)
        assert [n for at,k,n in frames if k == "t" and at < 300000000] == [1,9]
        assert any(n == 21 and k == "t" for at,k,n in frames)
