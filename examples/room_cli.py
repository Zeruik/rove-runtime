# SPDX-License-Identifier: MIT
"""Local room SDK and CLI. History is optional. Only fixed synthetic topics."""
import argparse
import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from room_changes import exchange, launch, number, pair, require, Snapshot, reconcile
from room_profile import rn

API="room/1"


def inspect(session,pin=None):
    from room_ledger import inspect as read
    report=read(session,pin)
    report["api"]=API
    report["status"]="complete" if report["ticks"]==6 else "closed_prefix"
    return report


async def query():
    async with launch() as (proc,sid):
        result=await exchange(proc,f"RPE1 {sid} STATE")
        Snapshot.parse(result,sid)
        require(result["status"]=="ok","state")
        return dict(api=API,scope="fresh_process",snapshot=result)


async def observe(period_ms=10,max_age_ms=8,*,change=None,history=False,events=False,cancel_after=None):
    """Run one finite session. Optional change is applied after two paired ticks."""
    settings=pair([period_ms,max_age_ms])
    require(type(events) is bool and type(history) is bool,"options")
    require(cancel_after is None or number(cancel_after,1,5),"cancel_after")
    if change is not None:
        change=pair(list(change))
        require(cancel_after is None or cancel_after>2,"cancel_before_change")
    async with launch() as (proc,sid):
        watching=events or history
        prefix=f"RPE1 {sid} "
        state=await exchange(proc,prefix+("WATCH" if watching else "STATE"))
        cursor=Snapshot.parse(state,sid)
        require(state["status"]=="ok" and cursor.revision==cursor.head==0,"startup")
        require(state["parameters"]["watching"]==watching,"subscription")
        journal=None
        if history:
            from room_ledger import Journal
            journal=Journal(cursor)
        changes=[]
        samples=[]
        reader=rn.Node({1:rn.Intent(),2:rn.Intent()})
        revision=0
        head=0
        current=cursor.values

        async def apply(op,args=""):
            nonlocal revision,cursor
            row=await exchange(proc,f"RNP1 {sid} {revision} {op}"+args)
            require(row["session"]==sid,"session")
            require(row["status"]=="ok",row["status"])
            require(row["revision"]==revision+1,"revision")
            if watching:
                batch=[row] if op=="SET" else []
                cursor=reconcile(cursor,row,batch,"live")
                if journal:
                    journal.append(op,row,batch)
                if batch:
                    changes.append(row["parameters"]["change"])
            revision+=1
            return row

        async def configure(values):
            nonlocal current,head
            if current!=values:
                await apply("SET",f" {values[0]} {values[1]}")
                head+=1
                current=values
            snap=await exchange(proc,prefix+"STATE")
            require(snap["status"]=="ok" and Snapshot.parse(snap,sid)==
                    Snapshot(sid,revision,head,current),"config_mismatch")
            for kind in (1,2):
                reader.intents[kind]=rn.Intent(age=values[1]*1000000)
            return snap

        snapshots=[await configure(settings)]
        await apply("START")
        for tick in range(1,7):
            if tick==3 and change is not None:
                await apply("PAUSE")
                snapshots.append(await configure(change))
                await apply("START")
            row=await apply("PAIR")
            for k,name in enumerate(("row","humidity_row"),1):
                event,=reader.feed((row[name]+"\n").encode("ascii"))
                require((event["kind"],event["seq"],event["event"])==
                        (k,tick,row["event"]),"reader_mismatch")
                samples.append(event)
            if tick==cancel_after:
                break
        end=await apply("CLOSE")
        require(end["state"]=="closed" and end["sequence"]==tick,"close")
        result=dict(api=API,session=sid,status="cancelled" if cancel_after else "complete",
                    state="closed",ticks=tick,revision=revision,head=head,values=current,
                    snapshots=snapshots,events=changes,samples=samples,history=None,retry=False)
        if history:
            verified=inspect(sid)
            require(verified["samples"]==len(samples) and verified["revision"]==revision
                    and verified["head"]==head and verified["values"]==current,"archive")
            result["history"]=dict(pin=verified["pin"],scope=verified["scope"])
        return result


async def restore(session,pin,*,history=False):
    require(type(pin) is str and len(pin)==64,"pin_required")
    prior=inspect(session,pin)
    require(prior["status"]=="complete","incomplete_session")
    result=await observe(*prior["values"],history=history,events=True)
    require(result["session"]!=session,"session_collision")
    result["settingsFrom"]=session
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    commands=p.add_subparsers(dest="op",required=True)
    commands.add_parser("query")
    run=commands.add_parser("run",allow_abbrev=False)
    run.add_argument("--period",type=int,default=10)
    run.add_argument("--age",type=int,default=8)
    run.add_argument("--change",type=int,nargs=2,metavar=("PERIOD","AGE"))
    run.add_argument("--events",action="store_true")
    run.add_argument("--history",action="store_true")
    run.add_argument("--cancel-after",type=int)
    for name in ("inspect","restore"):
        sub=commands.add_parser(name,allow_abbrev=False)
        sub.add_argument("session")
        sub.add_argument("--pin",required=name=="restore")
        if name=="restore":
            sub.add_argument("--history",action="store_true")
    args=p.parse_args()
    if args.op=="inspect":
        return inspect(args.session,args.pin)
    if args.op=="restore":
        job=restore(args.session,args.pin,history=args.history)
    elif args.op=="query":
        job=query()
    else:
        job=observe(args.period,args.age,change=args.change,events=args.events,
                    history=args.history,cancel_after=args.cancel_after)
    return asyncio.run(asyncio.wait_for(job,30))


if __name__=="__main__":
    try:
        print(json.dumps(main(),separators=(",",":")))
    except (ValueError,KeyError,OSError,TypeError,EOFError,RecursionError,asyncio.TimeoutError) as err:
        reason=str(err) if type(err) is ValueError else type(err).__name__
        print(json.dumps(dict(api=API,status="stopped",reason=reason,unconfirmed="unknown",retry=False)))
        sys.exit(2)
