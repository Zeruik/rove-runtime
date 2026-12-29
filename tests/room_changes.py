# SPDX-License-Identifier: MIT
"""RPE1 independent old-kit acceptance and local fault checks."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys


async def check(c):
    send=c.exchange
    async with c.launch() as (p,sid):
        initial=await c.watch(p,sid)
        prefix=f"RPE1 {sid} "
        assert initial.head==0 and initial.values==(100,8)
        for op in ("READ 0","READ -1","WATCH extra","READ 1 extra"):
            assert (await send(p,prefix+op))["status"]=="arguments"
        assert (await send(p,prefix+"READ 1"))["status"]=="ahead"
        for op,reason in (("SET 10 0","max_age_ms"),("SET 7 9","period_ms"),
                          ("SET 10 08","arguments")):
            bad=await send(p,f"RNP1 {sid} 0 "+op)
            assert bad["status"]==reason and "change" not in bad["parameters"]
            assert c.Snapshot.parse(bad,sid)==initial
        first=await send(p,f"RNP1 {sid} 0 SET 10 8")
        cursor=c.reconcile(initial,first,[first],"live")
        assert cursor.head==1
        same=await send(p,f"RNP1 {sid} 1 SET 10 8")
        assert "change" not in same["parameters"]
        cursor=c.reconcile(cursor,same,[])
        assert cursor.revision==2 and cursor.head==1
        for rev,op in enumerate(("START","STEP","PAUSE"),2):
            row=await send(p,f"RNP1 {sid} {rev} {op}")
            assert row["status"]=="ok" and "change" not in row["parameters"]
            if op=="STEP":
                assert c.Snapshot.parse(row,sid).head==1 and row["event"]=="measurement"
        # Simulate discarding the response. No repeat of this write.
        p.stdin.write(f"RNP1 {sid} 5 SET 20 9\n".encode())
        await p.stdin.drain()
        assert await p.stdout.readline()
        recovered=await c.catch_up(p,cursor)
        assert recovered.head==2 and recovered.values==(20,9) and recovered.revision==6
        state=await send(p,prefix+"STATE")
        history=await send(p,prefix+"READ 2")
        assert history["parameters"]["delivery"]=="history"
        assert c.reconcile(cursor,state,[history])==recovered
        errors=[]
        def reject(end,rows,code):
            try:
                c.reconcile(cursor,end,rows)
            except ValueError as e:
                assert str(e)==code
                errors.append(code)
            else:
                raise AssertionError("accepted inconsistent event")
        reject(state,[],"gap")
        reject(state,[history,history],"gap")
        for key,value,code in (("before",[11,8],"chain"),("after",[22,9],"state_mismatch"),
                               ("index",1,"order"),("revision",2,"order")):
            bad=deepcopy(history)
            bad["parameters"]["change"][key]=value
            reject(state,[bad],code)
        bad=deepcopy(history)
        bad["parameters"]["source"]="/lab/other"
        reject(state,[bad],"source")
        reject(state,[dict(history,period_ms=11)],"snapshot_changed")
        reject(state,[dict(history,session="bad")],"session")
        assert (await send(p,prefix+"STOP"))["parameters"]["watching"] is False
        for i in range(9):
            row=await send(p,f"RNP1 {sid} {6+i} SET {30+i} 9")
            assert row["status"]=="ok" and "parameters" not in row
            if i==0:
                anchor=c.Snapshot.parse(await send(p,prefix+"STATE"),sid)
        old=await send(p,prefix+"READ 3")
        assert old["status"]=="evicted" and old["parameters"]["oldest"]==4
        try:
            await c.catch_up(p,recovered)
        except ValueError as exc:
            assert str(exc)=="evicted"
        else:
            raise AssertionError("silent loss")
        latest=await c.catch_up(p,anchor)
        assert latest.head==11 and latest.values==(38,9)
        assert await c.watch(p,sid)==latest
        p.kill()
        await p.wait()
    async with c.launch() as (p,new):
        assert new!=sid
        assert (await send(p,prefix+"READ 11"))["status"]=="session"
        fresh=await c.watch(p,new)
        assert fresh.head==fresh.revision==0 and fresh.values==(100,8)
        assert (await send(p,f"RPE1 {new} READ 1"))["status"]=="ahead"
        restored=await send(p,f"RNP1 {new} 0 SET 38 9")
        committed=c.reconcile(fresh,restored,[restored],"live")
        assert committed.values==latest.values and committed.head==1
        assert (await send(p,f"RNP1 {new} 1 CLOSE"))["state"]=="closed"
        assert await c.catch_up(p,fresh)==committed.__class__(new,2,1,(38,9))
    return dict(platform=sys.platform,head=11,retained=[4,11],evicted=3,
                faults=errors,discardedReply="unknown",retries=0,restoredPair=[38,9],
                newHead=1,oldSession="rejected")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if len(sys.argv)==1:
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        import room_profile as baseline
        baseline.main()
        kit=baseline.KIT
        shutil.copyfile(baseline.ROOT/"examples/room_changes.py",kit/"examples/room_changes.py")
        for restore in ([],["--restore"]):
            lines=baseline.run(baseline.PY+[kit/"examples/room_changes.py",*restore]).splitlines()
            report=[json.loads(line) for line in lines]
            assert len(report)==3+len(restore) and report[1]["pair"]==[20,9]
            assert report[2]["newSessionDefaults"]==[100,8]
            if restore:
                assert report[3]["parameters"]["change"]["after"]==[20,9]
        shutil.copyfile(__file__,kit/"tests/room_changes.py")
        print(baseline.run(baseline.PY+[kit/"tests/room_changes.py","check"]).decode().strip())
    elif sys.argv[1:]==["check"]:
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"examples"))
        import room_changes as client
        print(json.dumps(asyncio.run(asyncio.wait_for(check(client),25)),separators=(",",":")))
