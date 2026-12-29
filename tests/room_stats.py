# SPDX-License-Identifier: MIT
"""Offline local service gate with a fresh Room SDK install and separate Python reader."""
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


async def verify(api, expected):
    async with api.connect() as c:
        a, r = await c.begin(1,"temperature")
        assert r["status"]=="pending"
        _, r = await c.begin(1,"temperature")
        assert (r["status"], r["state"])==("duplicate","pending")
        _, r = await c.begin(1,"humidity")
        assert r["status"]=="conflict"
        b, r = await c.begin(2,"humidity",2,5)
        assert r["status"]=="pending"
        busy, r = await c.begin(3,"humidity")
        assert r["status"]=="busy"
        assert (await c.finish(b))["stats"]==expected[1]
        assert (await c.finish(a))["stats"]==expected[0]
        assert (await c.finish(busy))["state"]=="busy"
        assert (await c.cancel(a))["state"]=="computed"
        assert (await c.finish(a))["status"]=="terminal"
        assert (await c.finish(api.Ticket(c.session,99)))["status"]=="unknown"
        ticket, _ = await c.begin(4,"humidity")
        assert (await c.cancel(ticket))["status"]=="cancelled"
        assert (await c.finish(ticket))["state"]=="cancelled"
        exp, _ = await c.begin(5,"humidity",ttl_ms=1)
        await asyncio.sleep(.04)
        assert (await c.finish(exp))["state"]=="expired"
        for i in range(6,33):
            t, result = await c.begin(i,"temperature")
            assert result["status"]=="pending"
            assert (await c.cancel(t))["status"]=="cancelled"
        assert (await c.begin(33,"temperature"))[1]["status"]=="limit"
        assert (await c.begin(1,"temperature"))[1]["status"]=="duplicate"
    assert c.process.returncode==0
    async with api.connect() as c:
        lost, _ = await c.begin(1,"temperature")
        c.process.kill()
        await c.process.wait()
        response = await c.finish(lost)
        assert response["status"]=="unknown" and response["retry"] is False and c.closed
    async with api.connect() as c:
        fresh, _ = await c.begin(1,"humidity",2,5)
        assert fresh.session!=lost.session
        assert (await c.cancel(lost))["status"]=="stale_session"
        assert (await c.finish(lost))["status"]=="stale_session"
        assert (await c.finish(fresh))["stats"]==expected[1]
        delayed, _ = await c.begin(2,"humidity")
        read = c.process.stdout.readline
        received = []
        async def hold():
            received.append(json.loads(await read()))
            await asyncio.Event().wait()
        c.process.stdout.readline = hold
        outcome = await c.finish(delayed,timeout=.25)
        assert received[0][3]=="result"
        assert outcome["status"]=="unknown" and outcome["reason"]=="timeout" and not outcome["retry"]
        try:
            await c.finish(delayed)
        except RuntimeError:
            pass
        else:
            raise AssertionError("unknown reissued")
    assert c.process.returncode==0
    async with api.connect() as c:
        for raw, reason in [(b'[]\n',"invalid"),(b'bad\n',"invalid"),
                            (b'["RQS2","x",1,"finish"]\n',"version")]:
            c.process.stdin.write(raw)
            assert json.loads(await asyncio.wait_for(c.process.stdout.readline(),3))[3]==reason
        c.process.stdin.write(b"x"*513+b"\n")
        assert await asyncio.wait_for(c.process.wait(),3)==0


def check(kit):
    sys.path.insert(0,str(kit/"examples"))
    import room_stats as api
    assert Path(api.__file__).resolve()==kit/"examples/room_stats.py"
    ordinary=json.loads(run(*PY,"examples/room_cli.py","run",cwd=kit))
    assert not ordinary["events"] and not ordinary["history"]
    expected=[]
    for kind,field,unit,lo,hi in ((1,"temperature","mC",1,6),(2,"humidity","m%RH",2,5)):
        rows=[r for r in ordinary["samples"] if r["kind"]==kind and lo<=r["seq"]<=hi]
        values=[r["value"] for r in rows]
        assert len(rows)==hi-lo+1 and sum(r["event"]=="late" for r in rows)==1
        stats=dict(field=field,unit=unit,first=lo,last=hi,count=len(rows),minimum=min(values),
                   maximum=max(values),total=sum(values),late=1,scope="history")
        expected.append(stats)
        cli=json.loads(run(*PY,"examples/room_stats.py",field,"--first",str(lo),"--last",str(hi),cwd=kit))
        assert cli["stats"]==stats and cli["status"]=="result"
    asyncio.run(asyncio.wait_for(verify(api,expected),45))
    assert not (kit/"build/profile-history").exists()
    print(json.dumps(dict(platform=sys.platform,api=api.API,ordinary=12,stats=expected,
          expired=1,cancelled=28,pendingLimit=2,ledgerLimit=32,refusedBusy=1,
          restart="stale_session",lost="unknown",heldReply="unknown",historyFiles=0,
          duplicate="duplicate",changed="conflict",retry=False),separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        folder=Path(tmp)
        kit=folder/"Service lab"
        package=ROOT/"build"/("room-kit-"+room_kit.VERSION)/room_kit.NAME
        if not package.exists():
            package=room_kit.save(folder)
        unpack(package,PIN,kit)
        shutil.copyfile(ROOT/"examples/room_stats.py",kit/"examples/room_stats.py")
        run("g++","-std=c++17","-O2","-Iinclude","examples/room_profile.cpp","-o","profile"+EXT,cwd=kit)
        check(kit)
