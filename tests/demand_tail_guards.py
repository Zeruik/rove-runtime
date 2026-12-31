# SPDX-License-Identifier: MIT
"""Offline checks of the tail reviewer. All edits are to in-memory copies only."""
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tests"))
import demand_tail_review as review


def main():
    base = ROOT/"evidence"
    raw = [json.loads((base/"demand-tail-setup.json").read_bytes())]
    for k in ("clocks","self","cells"):
        raw.append(review.lines((base/f"demand-tail-{k}-debian.jsonl").read_bytes()))
    report = review.report(*raw)
    if any(item["position_screen"] or item["old_scale_resolved"] for item in report.values()):
        raise ValueError("review changed for the published archive")
    # Force each failure independently. These are verifier checks, never timed trials.
    cases = [
        ("missing block", lambda a,b,c,d: d.pop()),
        ("duplicate cell", lambda a,b,c,d: d.__setitem__(2,d[1])),
        ("changed tail order", lambda a,b,c,d: d[1]["result"].update(p99_ns=1)),
        ("dropped expiry", lambda a,b,c,d: d[1]["result"].update(expired=524287)),
        ("dropped history", lambda a,b,c,d: d[1]["result"].update(history_at_expiry=0)),
        ("different mean", lambda a,b,c,d: d[1]["result"].update(checksum=0)),
        ("less work", lambda a,b,c,d: d[1]["result"].update(requests=1)),
        ("missing self pair", lambda a,b,c,d: c.pop()),
        ("wrong image", lambda a,b,c,d: c[0].update(image="first")),
        ("constant counted as real", lambda a,b,c,d: d[0].update(request_clock="steady")),
        ("constant made positive", lambda a,b,c,d: d[0]["result"].update(p99_ns=8)),
        ("child stderr", lambda a,b,c,d: d[-1].update(stderr_bytes=1)),
        ("missing empty probe", lambda a,b,c,d: b.pop()),
        ("different alignment", lambda a,b,c,d: a["images"]["first-16"]["lazy"].pop()),
        ("different code", lambda a,b,c,d: a["objects"]["clear-placed"].update(text_dump_sha256="")),
    ]
    for name, change in cases:
        fixture = deepcopy(raw)
        change(*fixture)
        try:
            review.report(*fixture)
        except ValueError:
            continue
        raise ValueError("accepted invalid fixture: " + name)

    # Artificial ranks test the decision logic only, never physical sensitivity.
    def logic(gap, tie=False):
        a, b, c, d = deepcopy(raw)
        for row in c:
            row["result"]["p99_ns"] = 100
        for i in (0,4):
            c[i]["result"]["p99_ns"] += 2
        for row in d:
            if row["arm"] in "ABCD":
                extra = gap if row["arm"] in "BC" else 0
                if tie and row["arm"] == "B" and row["block"] == 1:
                    extra = 0
                row["result"]["p99_ns"] = 100 + extra
        return tuple(t["position_screen"] for t in review.report(a,b,c,d).values())

    if logic(3) != (True,True) or logic(2) != (False,False) or logic(3,True) != (False,False):
        raise ValueError("strict comparison, matched phase or zero difference gate")
    if review.inspect() != report:
        raise ValueError("original evidence changed")
    print("PASS",len(cases),"rejections and 3 artificial rule checks. No workload or new timing.")


if __name__ == "__main__":
    main()
