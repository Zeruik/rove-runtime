# SPDX-License-Identifier: MIT
"""Offline N5 cross-check and negative controls. Never starts a workload."""
import copy
import json
from pathlib import Path
import runpy
import statistics
import tempfile

root=Path(__file__).resolve().parents[1]
study=runpy.run_path(str(root/"tests/timer_pair.py"))
ms=1_000_000


def require(value):
    if not value:
        raise ValueError("timer evidence disagreement")


def recount(trial,reader):
    valid=late=missing=0
    last=0
    for i,(sample,ref,celsius) in enumerate(trial[reader]["decisions"],1):
        if i!=5 and (reader=="fast" or i not in range(13,17)):
            last=i
        dispatch=trial["source"][i-1][1] if reader=="fast" else trial["schedule"][i-1][2]
        due=(100*i+20)*ms
        late+=dispatch>due
        if not sample:
            missing+=1
            continue
        require(dispatch<=sample<=trial[reader]["returned"][i-1])
        require(ref==(last if sample<=(100*last+350)*ms else 0))
        if ref:
            require(celsius==(20+.125*ref if ref<8 else 23))
            valid+=int(sample<=due and (i!=8 or ref==8) and
                       abs(celsius-(20+.125*i if i<8 else 23))<=.25)
    return valid,late,missing


def reject(row,n):
    try:
        study["validate"](row,row["os"],n)
    except ValueError:
        return
    raise ValueError("invalid evidence accepted")


def verify(path):
    rows=[json.loads(s) for s in path.read_text(encoding="ascii").splitlines()]
    result=study["report"](path)
    for name in ("fast","slow"):
        groups={k:[recount(r,name) for r in rows if r["arm"]==k] for k in "AB"}
        for k in groups:
            valid,late,absent=map(sum,zip(*groups[k]))
            require(valid==result[k][name]["valid"] and absent==result[k][name]["absent"])
            print(path.name,k,name,valid,"late dispatch",late,"absent",absent)
        if name=="fast":
            diffs=sorted(y[0]-x[0] for x,y in zip(groups["A"],groups["B"]))
            require(result["slots"]["bounds"]==[diffs[2],diffs[9]])
            require(result["slots"]["median"]==statistics.median(diffs))

    bad=copy.deepcopy(rows[0])
    bad["slow"]["decisions"][15][1:]=[12,23]
    reject(bad,0)
    bad=copy.deepcopy(rows[0])
    bad["schedule"][5][2]=0
    reject(bad,0)
    bad=copy.deepcopy(rows[0])
    bad["fast"]["returned"][0]=1
    reject(bad,0)
    bad=copy.deepcopy(rows[0])
    bad["archive_sha256"]="0"*64
    reject(bad,0)

    with tempfile.TemporaryDirectory() as folder:
        altered=Path(folder)/"mutation.jsonl"
        def simulate():
            altered.write_text("".join(json.dumps(r)+"\n" for r in cases), encoding="ascii")
            return study["report"](altered)
        cases=copy.deepcopy(rows)
        next(r for r in cases if r["arm"]=="B")["backend"]="fallback"
        require(not simulate()["improved"])
        cases=copy.deepcopy(rows)
        cases[0]["slow"]["returned"][5]=1160*ms
        changed=simulate()
        require(changed[rows[0]["arm"]]["recovery"]["injection_failures"]==1 and not changed["improved"])
        cases=copy.deepcopy(rows)
        cases[0]["fast"].update(decisions=[[0,0,0]]*19,returned=[0]*19)
        require(simulate()["p95_ns"] is None)


if __name__=="__main__":
    for os in ("win","wsl"):
        verify(root/"evidence"/("n5-"+os+".jsonl"))
