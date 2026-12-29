# SPDX-License-Identifier: MIT
"""Offline ROC1 phase trace. Run only on trusted, stopped synthetic sessions."""
import sys
import time

if __name__ == "__main__" and len(sys.argv)>1:
    print("entered",time.perf_counter_ns(),file=sys.stderr,flush=True)

import json
from pathlib import Path
import subprocess
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"examples"))
import room_owner as owner


def child(sid,stall):
    def mark(stage):
        print(stage,time.perf_counter_ns(),file=sys.stderr,flush=True)
        if stage==stall:
            time.sleep(4)  # before the named operation, test only
    mark("ready")
    result=owner.inspect(sid,True,mark)
    print(json.dumps(result))


def snapshot(root):
    return {p.name:owner.load(p) for p in root.iterdir()}


def trace(original,stall):
    sid=uuid4().hex
    path=owner.folder(sid)
    path.mkdir(exist_ok=False,parents=True)
    for name,data in original.items():
        (path/name).write_bytes(data.replace(ORIGINAL.encode(),sid.encode()))
    before=snapshot(path)
    start=time.perf_counter_ns()
    proc=subprocess.Popen([sys.executable,"-I","-B","-S",__file__,sid,stall],
                          stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    spawned=time.perf_counter_ns()
    limit=24 if stall=="none" else 2
    try:
        out,err=proc.communicate(timeout=limit)
        status="exit" if proc.returncode else "ok"
    except subprocess.TimeoutExpired:
        proc.kill()
        out,err=proc.communicate(timeout=5)
        status="timeout"
    end=time.perf_counter_ns()
    marks={k:int(v)-start for k,v in (line.split() for line in err.splitlines()
           if len(line.split())==2 and line.split()[1].isdigit())}
    marks={k.decode():v for k,v in marks.items()}
    after=snapshot(path)
    print(json.dumps(dict(os=sys.platform,stall=stall,limit=limit,status=status,
          spawnReturnNs=spawned-start,phaseStartNs=marks,totalNs=end-start,
          added=sorted(after.keys()-before.keys()),queueWaitNs=None)),flush=True)
    assert all(after[k]==v for k,v in before.items())
    if stall=="none":
        assert status=="ok" and marks["complete"]<=end-start
        obj=json.loads(out)
        assert obj["ownerState"]=="renamed_unknown" and obj["unknown"]==[6]
        assert obj["callbacksInvoked"]==0 and not obj["retry"]
        assert after["recovered.rn1"]==before["prior.rn1"]
    else:
        assert status=="timeout" and list(marks)[-1]==stall and not out
        assert "recovered.rn1" not in after
        assert owner.inspect(sid)["recoveredRows"]==0
        if stall=="rename":
            assert after["recovery.part"]==before["prior.rn1"]
        else:
            assert after==before


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if len(sys.argv)==3:
        child(*sys.argv[1:])
    else:
        # Seed from a new simulation or the original failed session in this workspace.
        if len(sys.argv)==2 and sys.argv[1]=="retained":
            candidates=list((ROOT/"build/roc1").glob("linux-*/build/owner-recovery/ac1e18afefe441d88d416d8825ed8d0d"))
            origin,=candidates
        elif len(sys.argv)==1:
            import asyncio
            origin=owner.folder(asyncio.run(asyncio.wait_for(owner.simulate("renamed",True),18))["session"])
        else:
            raise ValueError("use retained or no arguments")
        ORIGINAL=origin.name
        initial=snapshot(origin)
        assert "commit" not in initial and "live.rn1" in initial and "recovered.rn1" not in initial
        for phase in ("none","receipts","rename"):
            trace(initial,phase)
        assert snapshot(origin)==initial
