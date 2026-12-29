# SPDX-License-Identifier: MIT
"""Independently bracket the raw display reads and producer-side intervals."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy

d4 = runpy.run_path(str(Path(__file__).with_name("expiry_ledger.py")))["check"]
base = Path(__file__).resolve().parents[1]/"evidence"


def summarize(r):
    out = Counter()
    child = r["child"]
    assert r["total_B"] == child["total_B"]+sum(r["pipe_B"].values())
    endpoints = [(max(a for a,b in g), min(b for a,b in g)) for g in r["clock_ns"]]
    assert len(endpoints)==2 and all(a<=b for a,b in endpoints)
    res = r["resolution_ns"]
    low = min(a for a,b in endpoints)-res
    high = max(b for a,b in endpoints)+res
    out["width"] = high-low
    out["disjoint"] = int(max(a for a,b in endpoints)>min(b for a,b in endpoints))
    out["gap"] = max(b[1]-a[0] for a,b in zip(r["samples"],r["samples"][1:]))
    out["cpu"] = r["parent_cpu_ns"]+round(child.get("cpu_s",0)*1e9)
    out["total"] = r["total_B"]
    out["frames"] = r["pipe_B"]["frames"]+child["total_B"]
    if "wake" in child:
        with redirect_stdout(StringIO()):
            d4(child)
        for k in ("temperature","humidity"):
            out["fast"] += child[k]["fast"]["live"]
            out["slow"] += child[k]["slow"]["live"]
            out["history"] += sum(q[1]=="history" for q in child[k]["requests"])
            out["renderer"] += sum(x[0]=="paint" for x in child[k]["surface"]["events"])
    for idx,topic in enumerate(("t","h")):
        if topic not in r["blocks"]:
            assert "wake" not in child
            continue
        start,finish = r["blocks"][topic]
        assert finish-start >= 85_000_000
        changes = [x for x in r["writes"] if x[1]==topic]
        frames = {}
        prior = None
        for j,(why,_,old,new,a,b) in enumerate(changes):
            assert old == (prior[0] if prior else 0) and a<=b
            if prior:
                due = prior[2]
                frames[old]["off"] = (a,b)
                if not new or b>due+low:
                    out["retired"] += 1
                    if b<=due+low:
                        out["on_time"] += 1
                    elif a>due+high:
                        out["late"] += 1
                    else:
                        out["uncertain"] += 1
                    out["worst"] = max(out["worst"],b-due-low)
                if why=="guard":
                    next_show = next((x[4] for x in changes[j+1:] if x[3]),due+low)
                    out["early_blank"] += max(0,min(next_show,due+low)-b)
            if new:
                n,stamp,due,value = new
                assert why=="paint" and due==stamp+45000001 and n not in frames
                if "wake" in child:
                    expected = 21+(n-1)%5*.1 if not idx else 45+(n-1)%3
                    if stamp in (280000000,820000000):
                        expected += 3 if not idx else 10
                    assert abs(value-expected)<1e-10
                frames[n] = {"on":(a,b),"due":due}
                out["paints"] += 1
                out["invalid_start"] += int(b>due+low)
            if why=="refused":
                out["refused"] += 1
            prior = new
        assert prior is None and frames
        if "wake" in child:
            raw=child[("temperature","humidity")[idx]]["surface"]["events"]
            assert [e[1] for e in raw if e[0]=="paint"] and len(frames)+sum(
                e[0]=="refused" for e in changes)==sum(e[0]=="paint" for e in raw)
            assert set(frames) <= {e[1] for e in raw if e[0]=="paint"}
            out["upstream_late"] += sum(e[0]=="clear" and e[5]>e[3] for e in raw)
        first = next(iter(frames.values()))
        stale = blank = 0
        for a,b,t,h in r["samples"]:
            assert a<=b
            n=(t,h)[idx]
            if not n:
                assert not any(f["on"][1]<a and f["off"][0]>b for f in frames.values())
            if n:
                f=frames[n]
                assert b>=f["on"][0] and a<=f["off"][1]
                out["stale_samples"] += int(a>f["due"]+high)
            if a>max(start,first["due"])+high and b<finish+low:
                if n:
                    stale += 1
                else:
                    blank += 1
        out["stalls"] += 1
        out["saw_blank"] += int(blank>0)
        out["saw_stale"] += int(stale>0)
        out["unseen"] += int(stale+blank==0)
    if "wake" in child:
        assert out["paints"]+out["refused"]==out["renderer"]
    return out


if __name__=="__main__":
    for system in ["windows","linux"]:
        print(system)
        rows = [json.loads(x) for x in (base/f"guard-{system}.jsonl").read_text().splitlines()]
        assert len(rows)==9
        for policy in ("owner","deadline","early"):
            totals = Counter()
            subset=[r for r in rows if r["policy"]==policy]
            assert [r["child"]["wake"] for r in subset]==["ordinary","poll","event"]
            for row in subset:
                metrics=summarize(row)
                for k,v in metrics.items():
                    if k in ("width","gap","worst"):
                        totals[k]=max(totals[k],v)
                    else:
                        totals[k]+=v
            print(policy,json.dumps(dict(totals),sort_keys=True))
        for x in (base/f"stall-{system}.jsonl").read_text().splitlines():
            row=json.loads(x)
            m=summarize(row)
            print("single-process stall",row["policy"],m["saw_stale"],m["saw_blank"],m["worst"])
