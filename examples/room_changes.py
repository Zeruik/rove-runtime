# SPDX-License-Identifier: MIT
"""RPE1 local observer and bounded reconciliation over RNP1."""
import argparse
import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from room_profile import EXE, report, exchange


def require(value,reason):
    if not value:
        raise ValueError(reason)


def number(v,lo,hi):
    return type(v) is int and lo<=v<=hi


def pair(v):
    require(type(v) is list and len(v)==2 and number(v[0],8,60000)
            and number(v[1],1,60000),"invalid_pair")
    return tuple(v)


@dataclass(frozen=True)
class Snapshot:
    session: str
    revision: int
    head: int
    values: tuple

    @classmethod
    def parse(cls,row,sid):
        require(row["schema"]=="RNP1" and row["session"]==sid and
                re.fullmatch("[0-9a-f]{32}",sid),"session")
        p=row["parameters"]
        require(p["schema"]=="RPE1" and p["source"]=="/lab/room","source")
        rev,head=row["revision"],p["head"]
        require(number(rev,0,1024) and number(head,0,min(rev,1023))
                and number(p["oldest"],1,1023) and p["oldest"]==max(1,head-7)
                and type(p["watching"]) is bool,"cursor")
        values=pair([row["period_ms"],row["max_age_ms"]])
        require(head or values==(100,8),"initial_values")
        return cls(sid,rev,head,values)


def reconcile(previous,state,events,delivery="history"):
    """Return a new verified cursor only after the complete chain agrees."""
    require(state["status"]=="ok" and delivery in ("live","history"),"status")
    end=Snapshot.parse(state,previous.session)
    require(end.revision>=previous.revision and end.head>=previous.head,"rollback")
    require(end.head-previous.head<=8,"evicted")
    require(len(events)==end.head-previous.head,"gap")
    rev,values=previous.revision,previous.values
    for index,row in enumerate(events,previous.head+1):
        require(Snapshot.parse(row,previous.session)==end and row["status"]=="ok","snapshot_changed")
        p=row["parameters"]
        require(p.get("delivery")==delivery and (delivery!="live" or p["watching"]),"delivery")
        c=p["change"]
        require(number(c["index"],index,index) and number(c["revision"],rev+1,end.revision),"order")
        require(pair(c["before"])==values,"chain")
        new=pair(c["after"])
        require(new!=values,"no_change")
        rev,values=c["revision"],new
    require(values==end.values,"state_mismatch")
    return end


async def catch_up(proc,previous):
    prefix=f"RPE1 {previous.session} "
    state=await exchange(proc,prefix+"STATE")
    end=Snapshot.parse(state,previous.session)
    require(end.head-previous.head<=8,"evicted")
    rows=[await exchange(proc,prefix+f"READ {n}") for n in range(previous.head+1,end.head+1)]
    return reconcile(previous,state,rows)


@asynccontextmanager
async def launch():
    require(EXE.resolve()==EXE and EXE.is_file(),"compile_profile")
    p=await asyncio.create_subprocess_exec(str(EXE),stdin=asyncio.subprocess.PIPE,
                                           stdout=asyncio.subprocess.PIPE,limit=1024)
    try:
        hello=await report(p)
        require(hello["status"]=="ready" and hello["revision"]==0,"startup")
        yield p,hello["session"]
    finally:
        if p.returncode is None:
            p.stdin.close()
            try:
                await asyncio.wait_for(p.wait(),5)
            except asyncio.TimeoutError:
                p.kill()
                await p.wait()
                raise


async def watch(p,sid):
    row=await exchange(p,f"RPE1 {sid} WATCH")
    require(row["status"]=="ok" and row["parameters"]["watching"],"watch")
    return Snapshot.parse(row,sid)


async def update(p,current,period,age):
    row=await exchange(p,f"RNP1 {current.session} {current.revision} SET {period} {age}")
    changed=(period,age)!=current.values
    require(("change" in row["parameters"])==changed,"event_presence")
    end=reconcile(current,row,[row] if changed else [],"live")
    require(end.revision==current.revision+1 and end.values==(period,age),"update")
    print(json.dumps(row))
    return end


async def lesson(restore):
    async with launch() as (p,sid):
        cursor=await watch(p,sid)
        cursor=await update(p,cursor,10,8)
        # Intentional unsubscribe while the node keeps its own bounded journal.
        await exchange(p,f"RPE1 {sid} STOP")
        reply=await exchange(p,f"RNP1 {sid} 1 SET 20 9")
        require(reply["status"]=="ok" and "parameters" not in reply,"stop")
        saved=await catch_up(p,cursor)
        print(json.dumps({"historyThrough":saved.head,"pair":saved.values}))
    async with launch() as (p,sid):
        fresh=await watch(p,sid)
        require(fresh.session!=saved.session and fresh.revision==0,"restart")
        print(json.dumps({"newSessionDefaults":fresh.values,"historyContinued":False}))
        if restore:
            await update(p,fresh,*saved.values)


if __name__=="__main__":
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--restore",action="store_true",help="explicitly set the verified pair in a new session")
    try:
        asyncio.run(lesson(parser.parse_args().restore))
    except (ValueError,KeyError,TypeError,OSError,EOFError,asyncio.TimeoutError) as exc:
        sys.exit("Stopped. Unknown results are not retried. "+str(exc))
