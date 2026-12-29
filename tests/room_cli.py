# SPDX-License-Identifier: MIT
"""Exercise room/1 in a clean, pinned Preview 2 extraction."""
import json
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]


def main():
    sys.path.insert(0,str(ROOT/"tests"))
    import room_profile as base
    base.main()
    kit=base.KIT
    for name in ("room_changes.py","room_ledger.py","room_cli.py"):
        shutil.copyfile(ROOT/"examples"/name,kit/"examples"/name)
    shutil.copyfile(__file__,kit/"tests/room_cli.py")
    print(base.run(base.PY+[kit/"tests/room_cli.py","verify"]).decode().strip())
    with ZipFile(ROOT/"build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip") as z:
        assert all((kit/n).read_bytes()==z.read(n) for n in z.namelist())


def verify():
    import asyncio
    import subprocess
    from time import perf_counter_ns
    sys.path.insert(0,str(ROOT/"examples"))
    import room_cli as api
    import room_ledger as ledger
    assert Path(api.rn.__file__).resolve()==ROOT/"rove_observation/rove_node.py"
    def call(*args,fail=False):
        start=perf_counter_ns()
        p=subprocess.run([sys.executable,"-I","-B","-S",ROOT/"examples/room_cli.py",*args],
                         input=b"",capture_output=True,timeout=38)
        elapsed=perf_counter_ns()-start
        assert p.returncode==(2 if fail else 0),(p.stdout[:300],p.stderr[:300])
        return json.loads(p.stdout),len(p.stdout),elapsed

    async def mixed():
        async with api.launch() as (p,sid):
            for rev,op in enumerate(("START","PAIR","STEP")):
                reply=await api.exchange(p,f"RNP1 {sid} {rev} {op}")
                assert reply["status"]==("sample_mode" if rev==2 else "ok")
            assert reply["sequence"]==1 and reply["revision"]==2

    asyncio.run(mixed())
    assert call("query")[0]["snapshot"]["state"]=="configured"
    assert call("run","--age","0",fail=True)[0]["reason"]=="invalid_pair"
    assert call("run","--period","7",fail=True)[0]["reason"]=="invalid_pair"
    assert call("run","--cancel-after","0",fail=True)[0]["reason"]=="cancel_after"
    args=("run","--period","10","--age","9","--change","20","8")
    plain,size,ns=call(*args)
    watched,wsize,wns=call(*args,"--events")
    assert not ledger.BASE.exists()
    saved,hsize,hns=call(*args,"--history")
    assert not plain["events"] and not plain["history"] and not watched["history"]
    assert plain["samples"]==saved["samples"]==watched["samples"]
    assert saved["events"]==watched["events"] and len(watched["events"])==2
    assert [s["state"] for s in plain["snapshots"]]==["configured","paused"]
    rows=plain["samples"]
    assert len(rows)==12 and [r["kind"] for r in rows]==[1,2]*6
    assert [r["value"] for r in rows[1::2]]==[45000+50*i for i in range(6)]
    assert [r["seq"] for r in rows if r["event"]=="late"]==[4,4]
    assert [r["capture"]//1000000 for r in rows[::2]]==[10,20,40,60,80,100]
    sid=saved["session"]
    folder=ledger.folder(sid)
    before={p.name:p.read_bytes() for p in folder.iterdir()}
    legacy=list(api.rn.history(before["room.rn1"].splitlines(True)))
    assert legacy==[dict(row,event="history") for row in rows] or all(
        dict(r,event="history")==dict(h,at=h["visible"]) for r,h in zip(rows,legacy))
    assert len(legacy)==12
    pin=saved["history"]["pin"]
    cold=call("inspect",sid,"--pin",pin)[0]
    assert cold["mode"]=="PAIR" and cold["ticks"]==6 and not cold["current"]
    assert call("restore",sid,"--pin","0"*64,fail=True)[0]["reason"]=="pin_mismatch"
    new=call("restore",sid,"--pin",pin)[0]
    assert new["session"]!=sid and new["values"]==[20,8] and new["head"]==1
    assert new["samples"][0]["capture"]==20000000 and not new["history"]
    assert {p.name:p.read_bytes() for p in folder.iterdir()}==before
    cancelled=call("run","--cancel-after","3","--history")[0]
    assert cancelled["status"]=="cancelled" and len(cancelled["samples"])==6
    assert call("inspect",cancelled["session"])[0]["status"]=="closed_prefix"
    assert call("restore",cancelled["session"],"--pin",cancelled["history"]["pin"],
                fail=True)[0]["reason"]=="incomplete_session"
    old=subprocess.run([sys.executable,"-I","-B","-S",ROOT/"examples/room_ledger.py","record"],
                       input=b"",capture_output=True,timeout=35,check=True)
    old_session=json.loads(old.stdout.splitlines()[-1])
    assert call("inspect",old_session["session"])[0]["mode"]=="STEP"
    sdk=asyncio.run(api.observe(100,8,history=True))
    assert sdk["head"]==0 and len(sdk["samples"])==12
    print(json.dumps(dict(platform=sys.platform,api="room/1",observations=len(rows),late=2,
          modes=["plain","events","history"],storedBytes=[0,0,sum(map(len,before.values()))],
          archiveBytes=len(before["room.rn1"]),stdoutBytes=[size,wsize,hsize],
          singleRunWallNs=[ns,wns,hns],events=2,oldReader=len(legacy),
          cancelledTicks=3,cancelRestore="refused",restartPair=new["values"],
          oldArchive="unchanged"),separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if len(sys.argv)==1:
        main()
    elif sys.argv[1:]==["verify"]:
        verify()
