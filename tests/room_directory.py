# SPDX-License-Identifier: MIT
"""Real owned pipes plus deterministic lease tests. No host enumeration."""
import asyncio
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/"tests")]
from observation_package import EXT, unpack
from room_hosted import PY, run
from room_kit import PIN
from tools import room_kit


def rejects(reason,fn,*args,**kwargs):
    try:
        fn(*args,**kwargs)
    except ValueError as exc:
        assert str(exc)==reason,exc
    else:
        raise AssertionError(reason)


def limits(api):
    now=[0]
    d=api.Directory(1,clock=lambda:now[0])
    assert d.snapshot()["nodes"]=={}
    sid="1"*32
    rejects("interface_version",d.register,"room",sid,"RNP2","active")
    h=d.register("room",sid,"RNP1","active")
    rejects("duplicate_session",d.register,"room",sid,"RNP1","active")
    rejects("occupied",d.register,"room","2"*32,"RNP1","active")
    rejects("foreign_directory",api.Directory().withdraw,h)
    now[0]=999999
    assert d.snapshot()["nodes"]["room"]["within_lease"]
    now[0]+=1
    assert d.snapshot()["nodes"]["room"]["status"]=="expired"
    rejects("terminal",d.withdraw,h)
    rejects("duplicate_session",d.register,"room",sid,"RNP1","active")
    for n in range(2,33):
        current=d.register("room",f"{n:032x}","RNP1","paused")
        assert not d.snapshot()["nodes"]["room"]["within_lease"]
        d.withdraw(current)
    rejects("directory_full",d.register,"room","3"*32,"RNP1","active")
    now[0]-=1
    rejects("clock_unknown",d.snapshot)
    now[0]+=2
    rejects("clock_unknown",d.snapshot)


async def actual(api,key,other):
    d=api.Directory(30000)
    source=api.register_archive(d,*key)
    async with api.room_stats.connect(source=key) as reader:
        service=await api.register_stats(d,reader,source)
        async with api.launch() as (proc,sid):
            await api.exchange(proc,f"RNP1 {sid} 0 START")
            pair=await api.exchange(proc,f"RNP1 {sid} 1 PAIR")
            live=await api.register_pair(d,proc,sid,pair)
            g=d.snapshot()
            assert all(n["within_lease"] for n in g["nodes"].values())
            assert g["edges"][0]["session"]==key[0]!=sid
            g["nodes"].clear()
            assert len(d.snapshot()["nodes"])==3
            proc.kill()
            await proc.wait()
            after=d.snapshot()["nodes"]
            assert after["room"]["status"]=="unknown" and after["stats"]["within_lease"]
            ticket,_=await reader.begin(2,"temperature")
            assert (await reader.finish(ticket))["stats"]["total"]==123000
        async with api.launch() as (p,new):
            await api.exchange(p,f"RNP1 {new} 0 START")
            second=await api.exchange(p,f"RNP1 {new} 1 PAIR")
            fresh=await api.register_pair(d,p,new,second)
            assert new!=sid and fresh.generation>live.generation
            rejects("stale_generation",d.withdraw,live)
            d.withdraw(fresh)
        d.withdraw(source)
        assert d.snapshot()["nodes"]["stats"]["status"]=="dependency_unknown"
        replacement=api.register_archive(d,*other)
        changed=d.snapshot()
        assert changed["edges"][0]["status"]=="replaced"
        assert not changed["nodes"]["stats"]["within_lease"]
        try:
            await api.register_stats(d,reader,replacement)
        except ValueError as exc:
            assert str(exc)=="source_mismatch"
        else:
            raise AssertionError("misbound service")
        reader.process.kill()
        await reader.process.wait()
        assert d.snapshot()["nodes"]["stats"]["status"]=="unknown"
    async with api.room_stats.connect(source=other) as reader:
        await api.register_stats(d,reader,replacement)
        rejects("stale_generation",d.withdraw,service)
        assert d.snapshot()["nodes"]["stats"]["within_lease"]
    timed=api.Directory(10)
    timed.register("room",new,"RNP1","active")
    await asyncio.sleep(.05)
    assert timed.snapshot()["nodes"]["room"]["status"]=="expired"


def exercise(kit):
    sys.path.insert(0,str(kit/"examples"))
    import room_directory as api
    assert Path(api.__file__).resolve()==kit/"examples/room_directory.py"
    limits(api)
    def capture(age):
        data=json.loads(run(*PY,"examples/room_cli.py","run","--age",age,"--history",cwd=kit))
        return data["session"],data["history"]["pin"]
    first,second=capture("1"),capture("9")
    root=kit/"build/profile-history"
    saved={p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
    assert (root/first[0]/"room.rn1").read_bytes()==(root/second[0]/"room.rn1").read_bytes()
    output=run(*PY,"examples/room_directory.py",*first,cwd=kit)
    before,after,last=[json.loads(line) for line in output.splitlines()]
    assert before["schema"]=="RLD1" and list(before["nodes"])==["archive","stats","room"]
    assert before["nodes"]["room"]["interfaces"][1:]==[
        "RN1 /room/temp temperature/1 mC","RN1 /room/humidity humidity/1 m%RH"]
    assert after["nodes"]["room"]["status"]=="withdrawn" and after["nodes"]["stats"]["within_lease"]
    assert all(n["status"]=="withdrawn" for n in last["nodes"].values())
    asyncio.run(asyncio.wait_for(actual(api,first,second),60))
    assert not (kit/"build/room-jobs").exists()
    assert saved=={p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
    print(json.dumps(dict(platform=sys.platform,schema="RLD1",roles=3,edges=1,activeLimit=3,
          registrationLimit=32,exit="unknown",restarted=2,oldHandles="rejected",
          archiveReplacement="dependency_unknown",survivingQuery=123000,
          expired=True,clockRollback="refused",history="unchanged",jobFiles=0),separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        folder=Path(tmp)
        kit=folder/"Room directory"
        package=ROOT/"build"/("room-kit-"+room_kit.VERSION)/room_kit.NAME
        if not package.exists():
            package=room_kit.save(folder)
        unpack(package,PIN,kit)
        for name in ("room_stats.py","room_directory.py"):
            shutil.copyfile(ROOT/"examples"/name,kit/"examples"/name)
        run("g++","-std=c++17","-O2","-Iinclude","examples/room_profile.cpp","-o","profile"+EXT,cwd=kit)
        exercise(kit)
