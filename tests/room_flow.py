# SPDX-License-Identifier: MIT
"""Run the unified entry point against identical RN1 bytes with different age rules."""
import asyncio
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/"tests")]
from observation_package import EXT, unpack
from room_hosted import PY, run
from room_kit import PIN
from tools import room_kit


def exercise(kit):
    sys.path.insert(0,str(kit/"examples"))
    import room_flow as api
    assert Path(api.__file__).resolve()==kit/"examples/room_flow.py"

    def call(*args,fail=False):
        p=sp.run([*PY,"examples/room_flow.py",*args],cwd=kit,timeout=45,
                 input=b"",capture_output=True)
        assert p.returncode==(2 if fail else 0),(p.stdout[:200],p.stderr[:300])
        events=[json.loads(line) for line in p.stdout.splitlines()]
        assert events
        return events[-1]

    def capture(age,*options):
        return call("run","--age",age,"--change","20","9",*options)

    jobs=kit/"build/room-jobs"
    histories=kit/"build/profile-history"
    assert call("query")["snapshot"]["state"]=="configured"
    plain=capture("1")
    events=capture("1","--events")
    assert not histories.exists() and not jobs.exists()
    assert not plain["events"] and len(events["events"])==2
    a=capture("1","--history")
    b=capture("9","--history")
    assert plain["samples"]==events["samples"]==a["samples"]
    assert a["events"]==events["events"] and len(a["samples"])==12
    first=(a["session"],a["history"]["pin"])
    second=(b["session"],b["history"]["pin"])
    assert first[0]!=second[0] and first[1]!=second[1]
    root=histories/first[0]
    raw=(root/"room.rn1").read_bytes()
    assert raw==(histories/second[0]/"room.rn1").read_bytes()
    saved={p:p.read_bytes() for p in histories.rglob("*") if p.is_file()}
    assert call("inspect",first[0],"--pin",first[1])["values"]==[20,9]
    assert call("stats",first[0],second[1],"temperature",fail=True)["reason"]=="pin_mismatch"
    assert call("stats",*first,"temperature","--first","5","--last","2",fail=True)["reason"]=="query"
    full={}
    for field,kind in (("temperature",1),("humidity",2)):
        result=call("stats",*first,field)
        assert result["source"]==dict(session=first[0],pin=first[1])
        assert result["session"]!=first[0]
        x=result["stats"]
        y=call("stats",*second,field)["stats"]
        assert x["late"]==2 and y["late"]==0 and dict(x,late=0)==y
        subset=call("stats",*first,field,"--first","2","--last","5")["stats"]
        rows=[r for r in a["samples"] if r["kind"]==kind and 2<=r["seq"]<=5]
        assert subset["count"]==len(rows)==4 and subset["late"]==1
        assert subset["total"]==sum(r["value"] for r in rows)
        full[field]={k:x[k] for k in ("minimum","maximum","count","total","unit")}
    assert not jobs.exists()

    async def reconnect():
        async with api.room_stats.connect(source=first) as reader:
            old,answer=await reader.begin(1,"temperature")
            assert answer["status"]=="pending"
        async with api.room_stats.connect(source=first) as reader:
            new,_=await reader.begin(1,"temperature")
            assert (await reader.cancel(old))["status"]=="stale_session"
            assert (await reader.finish(new))["stats"]["late"]==2
    asyncio.run(reconnect())
    assert not jobs.exists()
    progress=[]
    def feedback(row):
        progress.append(row["done"])
        if row["done"]==2:
            assert call("status",*first,"1")["outcome"]=="unknown"
            assert call("cancel",*first,"1")["state"]=="cancel_requested"
    assert api.start(*first,1,feedback=feedback)["state"]=="cancelled"
    assert progress==[0,1,2] and call("status",*first,"1")["outcome"]=="cancelled"
    assert call("start",*first,"2")["result"]==full
    assert call("status",*second,"2",fail=True)["reason"]=="unknown_job"
    assert call("start",*first,"2",fail=True)["reason"]=="duplicate"
    def stop(row):
        if row["done"]==3:
            raise InterruptedError
    try:
        api.start(*first,3,feedback=stop)
    except InterruptedError:
        pass
    else:
        raise AssertionError("interruption")
    interrupted=call("status",*first,"3")
    assert interrupted["outcome"]=="unknown" and interrupted["done"]==3 and not interrupted["retry"]
    assert call("start",*first,"3",fail=True)["reason"]=="duplicate"
    db=jobs/"jobs.sqlite"
    snapshot=db.read_bytes()
    report=call("status",*first,"2")
    assert report["result"]==full and report["receipt"]=="unknown"
    assert asyncio.run(api.stats(*first,"humidity",2,5))["stats"]["late"]==1
    assert db.read_bytes()==snapshot and all(p.read_bytes()==v for p,v in saved.items())
    # Damage only a disposable second fixture after verifying the original sources.
    bad=histories/second[0]/"room.rn1"
    bad.write_bytes(raw[:-1])
    assert call("stats",*second,"humidity",fail=True)["reason"]=="archive_mismatch"
    assert call("start",*second,"4",fail=True)["reason"]=="archive_mismatch"
    assert db.read_bytes()==snapshot and (root/"room.rn1").read_bytes()==raw
    print(json.dumps(dict(platform=sys.platform,ordinary=12,events=2,ordinaryFiles=0,
            sameRN1=len(raw),historyBytes=sum(p.stat().st_size for p in root.iterdir()),
            latePerField=[2,0],subsetLate=1,serviceJobMatch=True,serviceJobBytesBeforeStart=0,
            goals=3,dbBytes=len(snapshot),cancelledAt=2,unknownAt=3,receipt=report["receipt"],
            stale="refused",corrupt="refused",retry=False),separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        folder=Path(tmp)
        kit=folder/"Room workflow"
        package=ROOT/"build"/("room-kit-"+room_kit.VERSION)/room_kit.NAME
        if not package.exists():
            package=room_kit.save(folder)
        unpack(package,PIN,kit)
        for name in ("room_stats.py","room_job.py","room_flow.py"):
            shutil.copyfile(ROOT/"examples"/name,kit/"examples"/name)
        run("g++","-std=c++17","-O2","-Iinclude","examples/room_profile.cpp","-o","profile"+EXT,cwd=kit)
        exercise(kit)
