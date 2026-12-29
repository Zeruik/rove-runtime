# SPDX-License-Identifier: MIT
"""Independent trace accounting. No ROS libraries or network."""
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def review(row):
    profile=row["profile"]
    assert row["run"]==52454602091 and row["job"]==162268631566
    assert row["revision"]=="0703b15f9de44269a838621ee245a7092744510a"
    assert row["archive"]=="820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
    assert row["processing"]=="unknown" and row["retry"] is False
    assert row["filesUnchanged"]==8 and row["localExpired"]==1
    assert row["reconnected"] and row["staleRejected"]
    expected=[(1,1),(2,1),(1,2),(1,3),(2,2),(1,4),(1,5),(2,3),(1,6)]
    trace=row["trace"]
    assert [(i["kind"],i["seq"]) for i in trace]==expected
    assert row["rawAmbiguous"]==2*len(trace)
    reordered=0
    for index,t in enumerate(trace):
        assert t["firstQueued"] in ("a","b")
        reordered+=t["firstQueued"]=="b"
        assert t["epochA"]==(1 if index<5 else 2)
        assert t["resultB"]=="history_match"
        assert t["resultA"]==("cancelled_unknown" if index==4 else "history_match")
        if profile=="noetic":
            original=t["seq"]
            offset=0 if index<5 else (3 if t["kind"]==1 else 2)
            assert t["headerSeq"]==[original-offset,original]
        else:
            assert t["headerSeq"]==[None,None]
    assert row["associated"]==17 and row["cancelledUnknown"]==1
    return dict(profile=profile,bFirst=reordered,wrongIfAssumeAFirst=2*reordered,
                sameHeaderPairs=sum(t["headerSeq"][0]==t["headerSeq"][1] for t in trace))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    rows=[json.loads(line) for line in (ROOT/"evidence/room-overlap.jsonl").read_text().splitlines()]
    assert [r["profile"] for r in rows]==["noetic","humble","jazzy"]
    print(json.dumps([review(r) for r in rows]))
