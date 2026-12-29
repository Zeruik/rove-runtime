# SPDX-License-Identifier: MIT
"""RNP1 Preview 2 overlay. Fixed offline kit, no downloads."""
import asyncio
import json
from pathlib import Path
import shutil
import sys
from uuid import uuid4
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from observation_package import unpack,compile_example,run,digest
from room_owner import ZIP,PIN
KIT=ROOT/"build/room-profile"/(sys.platform+"-"+uuid4().hex)
PY=[sys.executable,"-I","-B","-S"]


async def exercise(client):
    async def open_session():
        p=await asyncio.create_subprocess_exec(str(client.EXE),stdin=asyncio.subprocess.PIPE,
                                               stdout=asyncio.subprocess.PIPE,limit=1024)
        return p,await client.report(p)
    p,hello=await open_session()
    sid=hello["session"]
    assert hello["status"]=="ready" and hello["revision"]==0
    assert hello["state"]=="configured" and hello["period_ms"]==100 and hello["max_age_ms"]==8
    snapshot=await client.exchange(p,"GET")
    rejected=[]
    async def call(op,expected="ok",raw=False):
        nonlocal snapshot
        rev=snapshot["revision"]
        command=op if raw else f"RNP1 {sid} {rev} {op}"
        result=await client.exchange(p,command)
        assert result["status"]==expected,(op,result)
        if expected!="ok":
            assert {**result,"status":"ok"}==snapshot
            rejected.append(expected)
        else:
            assert result["revision"]==rev+1
        after=await client.exchange(p,"GET")
        assert after=={k:v for k,v in {**result,"status":"ok"}.items()
                      if k not in ("event","row","variance_C2")}
        snapshot=after
        return result
    try:
        await call("STEP","inactive")
        await call("PAUSE","inactive")
        await call(f"RNP2 {sid} 0 START","version",True)
        await call(f"RNP1 {sid} 01 START","revision",True)
        await call("START extra","arguments")
        await call("SET 8 1")
        await call("SET 60000 60000")
        await call("SET 7 8","period_ms")
        await call("SET 60001 8","period_ms")
        await call("SET 10 0","max_age_ms")
        await call("SET 10 60001","max_age_ms")
        await call("SET 10 -1","arguments")
        await call("SET 10 8")
        await call("START")
        await call("START","already_active")
        await call("SET 11 11","pause_required")
        await call("STEP")
        await call("PAUSE")
        await call("STEP","inactive")
        await call("SET 15 9")
        await call("START")
        for i in range(2,7):
            item=await call("STEP")
            decoded=client.rn.decode((item["row"]+"\n").encode())
            assert decoded["capture"]==(10+(i-1)*15)*1000000
            assert decoded["seq"]==i and decoded["value"]==20000+(i-1)*200
            assert item["event"]=="measurement" and item["variance_C2"]==0.04
        await call("STEP","exhausted")
        await call("CLOSE")
        await call("START","closed")
        await call("SET 10 8","closed")
        p.stdin.close()
        assert await p.wait()==0
    finally:
        if p.returncode is None:
            p.kill()
            await p.wait()
    p,fresh=await open_session()
    current=fresh["session"]
    try:
        assert current!=sid and fresh["revision"]==0 and fresh["period_ms"]==100
        assert (await client.exchange(p,f"RNP1 {sid} 0 START"))["status"]=="session"
        assert (await client.exchange(p,f"RNP1 {current} 0 START"))["status"]=="ok"
        # A competing stale precondition is refused before sampling.
        assert (await client.exchange(p,f"RNP1 {current} 0 STEP"))["status"]=="stale_revision"
        # Simulated lost response. Discard it and only query state. Never reissue STEP.
        p.stdin.write(f"RNP1 {current} 1 STEP\nGET\n".encode())
        await p.stdin.drain()
        assert await p.stdout.readline()
        view=await client.report(p)
        assert view["sequence"]==1 and view["revision"]==2 and "row" not in view
        p.kill()
        await p.wait()
    finally:
        if p.returncode is None:
            p.kill()
            await p.wait()
    p,again=await open_session()
    try:
        assert again["session"]!=current and again["sequence"]==0
        stale=await client.exchange(p,f"RNP1 {current} 0 STEP")
        assert stale["status"]=="session" and stale["sequence"]==0
        p.stdin.close()
        assert await p.wait()==0
    finally:
        if p.returncode is None:
            p.kill()
            await p.wait()
    return rejected


def main():
    package=ROOT/"build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip"
    KIT.parent.mkdir(exist_ok=True,parents=True)
    unpack(package,ZIP,KIT)
    for f in ("include/rove/room_profile.hpp","examples/room_profile.cpp","examples/room_profile.py"):
        assert not (KIT/f).exists()
        shutil.copyfile(ROOT/f,KIT/f)
    exe=compile_example(KIT,"profile","room_profile")
    from importlib.util import spec_from_file_location,module_from_spec
    spec=spec_from_file_location("profile_lesson",KIT/"examples/room_profile.py")
    client=module_from_spec(spec)
    spec.loader.exec_module(client)
    assert Path(client.rn.__file__).resolve()==KIT/"rove_observation/rove_node.py"
    errors=asyncio.run(asyncio.wait_for(exercise(client),25))
    for raw in (b"GET",b"a"*161+b"\n"):
        result=run([exe],raw,True)
        assert result.returncode==2 and len(result.stdout.splitlines())==1
    for raw in (b"GET\0\n",b"GET\t\n"):
        assert json.loads(run([exe],raw).splitlines()[1])["status"]=="syntax"
    lesson=[json.loads(x) for x in run(PY+[KIT/"examples/room_profile.py"]).splitlines()]
    events=[r["event"] for r in lesson if "event" in r]
    assert events==["measurement"]*3+["late"]+["measurement"]*2
    assert lesson[-1]["state"]=="closed"
    old=compile_example(KIT,"room","room_observe")
    archive=KIT/"prior.rn1"
    run(PY+[KIT/"examples/room_observe.py",old,archive])
    assert digest(archive)==PIN and len(list(client.rn.history(archive.read_bytes().splitlines(True))))==9
    with ZipFile(package) as z:
        assert all((KIT/n).read_bytes()==z.read(n) for n in z.namelist())
    print(json.dumps(dict(platform=sys.platform,kit=ZIP,prior=PIN,events=events,
          capturesMs=[int(x["row"].split()[4])//1000000 for x in lesson if "row" in x],
          rejected=errors,staleRevision="rejected",foreignSessions=2,droppedReply="unknown",
          automaticRetries=0,final=lesson[-1]["state"]),separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    main()
