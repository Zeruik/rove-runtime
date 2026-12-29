# SPDX-License-Identifier: MIT
"""RPJ1. Single-writer, bounded, offline history of the synthetic room profile."""
import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"examples"))
from room_changes import Snapshot, exchange, launch, number, reconcile, require, watch
from room_profile import rn

BASE=ROOT/"build"/"profile-history"
LIMIT=32


def folder(sid):
    require(re.fullmatch("[0-9a-f]{32}",sid),"session")
    path=BASE/sid
    require(path.resolve()==path,"unsafe_root")
    return path


def encode(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def digest(data):
    return sha256(data).hexdigest()


def load(path):
    require(path.resolve()==path and path.is_file(),"missing_file")
    with path.open("rb") as f:
        raw=f.read(2049)
    require(0<len(raw)<=2048,"size")
    return raw


def create(path,raw):
    require(0<len(raw)<=2048,"size")
    with path.open("xb") as f:
        require(f.write(raw)==len(raw),"short_write")
        f.flush()
        os.fsync(f.fileno())


def history(rows):
    body=b"".join(rows)
    raw=rn.MAGIC+body+b"END "+digest(body).encode()+b"\n"
    require(len(list(rn.history(raw.splitlines(True))))==len(rows),"invalid_archive")
    return raw


class Replay:
    """Validate transitions independently of the writing process."""
    def __init__(self,sid):
        self.sid=sid
        self.snap=Snapshot(sid,0,0,(100,8))
        self.state="configured"
        self.rows=[]
        self.ticks=0
        self.mode=None
        self.capture=0
        self.changes=[]
        self.chain=digest(encode(["RPJ1","/lab/room",sid]))

    def accept(self,raw):
        obj=json.loads(raw)
        require(encode(obj)==raw and obj["schema"]=="RPJ1" and obj["previous"]==self.chain,"chain")
        op,row,events=obj["op"],obj["snapshot"],obj["events"]
        require(type(events) is list and len(events)<=8 and self.state!="closed","invalid_batch")
        end=reconcile(self.snap,row,events,obj["delivery"])
        count=end.revision-self.snap.revision
        require(1<=count and end.revision<=LIMIT,"revision")
        if obj["delivery"]=="live":
            require(events==([row] if op=="SET" else []),"live_conflict")
        else:
            require(op=="SET" and "change" not in row["parameters"],"history_conflict")
        if op=="SET":
            require(self.state in ("configured","paused") and count==len(events),"missing_change")
            for event in events:
                item=event["parameters"]["change"]
                self.changes.append(dict(item,delivery=obj["delivery"]))
        else:
            require(not events and count==1,"missing_revision")
            if op=="START":
                require(self.state in ("configured","paused") and self.ticks<6,"start")
                self.state="active"
            elif op=="PAUSE":
                require(self.state=="active","pause")
                self.state="paused"
            elif op in ("STEP","PAIR"):
                require(self.mode in (None,op),"sample_mode")
                self.mode=op
                n=self.ticks+1
                require(self.state=="active" and n<=6,"step")
                self.capture+=end.values[0]*1000000
                lag=8 if n==4 else 1
                line=f"RN1 lab 1 {n} {self.capture} {self.capture+lag*1000000} {20000+(n-1)*200}"
                require(row["row"]==line and row["variance_C2"]==0.04 and
                        row["event"]==("late" if lag>=end.values[1] else "measurement"),"sample")
                self.rows.append((line+"\n").encode())
                if op=="PAIR":
                    humidity=f"RN1 lab 2 {n} {self.capture} {self.capture+lag*1000000} {45000+(n-1)*50}"
                    require(row["humidity_row"]==humidity,"humidity")
                    self.rows.append((humidity+"\n").encode())
                self.ticks=n
            elif op=="CLOSE":
                self.state="closed"
            else:
                raise ValueError("operation")
        require(row["state"]==self.state and number(row["sequence"],self.ticks,self.ticks),"state")
        require(("row" in row)==(op in ("STEP","PAIR")) and ("humidity_row" in row)==(op=="PAIR"),"unexpected_row")
        self.snap=end
        self.chain=digest(raw)

    def seal(self):
        require(self.state=="closed","unclosed")
        return encode(["RPJ1",self.sid,self.snap.revision,self.snap.head,self.chain,digest(history(self.rows))])


class Journal:
    def __init__(self,initial):
        self.path=folder(initial.session)
        self.view=Replay(initial.session)
        require(initial==self.view.snap,"not_fresh")
        self.path.mkdir(parents=True,exist_ok=False)
        self.stopped=False

    def append(self,op,row,events,delivery="live"):
        require(not self.stopped,"stopped")
        self.stopped=True
        raw=encode(dict(schema="RPJ1",previous=self.view.chain,op=op,snapshot=row,
                        events=events,delivery=delivery))
        rev=self.view.snap.revision+1
        self.view.accept(raw)
        create(self.path/f"{rev:02}.json",raw)
        if op=="CLOSE":
            create(self.path/"room.rn1",history(self.view.rows))
            create(self.path/"sealed",self.view.seal())
        else:
            self.stopped=False


def inspect(sid,pin=None):
    path=folder(sid)
    view=Replay(sid)
    names={"sealed","room.rn1"}
    while view.snap.revision<LIMIT:
        entry=path/f"{view.snap.revision+1:02}.json"
        if not entry.exists():
            break
        names.add(entry.name)
        view.accept(load(entry))
    if not (path/"sealed").exists():
        if (path/"stop").exists():
            stop=json.loads(load(path/"stop"))
            require(stop[:3]==["RPJ1",sid,view.chain] and stop[3] in ("evicted","unknown_reply"),"stop")
            raise ValueError(stop[3])
        raise ValueError("incomplete")
    require(not (path/"stop").exists(),"conflicting_end")
    require(all(f.name in names for f in path.iterdir()),"unexpected_file")
    seal=load(path/"sealed")
    require(seal==view.seal(),"seal_mismatch")
    require(load(path/"room.rn1")==history(view.rows),"archive_mismatch")
    if pin is not None:
        require(pin==digest(seal),"pin_mismatch")
    return dict(schema="RPJ1",session=sid,source="/lab/room",scope="closed_history",
                revision=view.snap.revision,head=view.snap.head,values=view.snap.values,
                events=view.changes,samples=len(view.rows),ticks=view.ticks,mode=view.mode,pin=digest(seal),
                current=False,independentWitness=False,retry=False)


async def record(restored=None,miss=2,interrupt=False):
    async with launch() as (p,sid):
        cursor=await watch(p,sid)
        journal=Journal(cursor)
        print(json.dumps(dict(session=sid,initial=cursor.values,head=0)),flush=True)
        if restored:
            require(sid!=restored["session"],"same_session")
        async def mutation(op,args=""):
            now=journal.view.snap
            require(now.revision<LIMIT,"full")
            reply=await exchange(p,f"RNP1 {sid} {now.revision} {op}"+args)
            require(reply["status"]=="ok",reply["status"])
            journal.append(op,reply,[reply] if op=="SET" else [])
        period,age=restored["values"] if restored else (10,8)
        if (period,age)!=cursor.values:
            await mutation("SET",f" {period} {age}")
        await mutation("START")
        await mutation("STEP")
        if restored:
            for _ in range(5):
                await mutation("STEP")
            await mutation("CLOSE")
            return inspect(sid)
        await mutation("PAUSE")
        prefix=f"RPE1 {sid} "
        before=journal.view.snap
        require((await exchange(p,prefix+"STOP"))["status"]=="ok","stop")
        if interrupt:
            p.stdin.write(f"RNP1 {sid} {before.revision} SET 18 9\n".encode())
            await p.stdin.drain()
            require(await p.stdout.readline(),"unexpected_eof")
            p.kill()
            await p.wait()
            create(journal.path/"stop",encode(["RPJ1",sid,journal.view.chain,"unknown_reply"]))
            raise ValueError("unknown_reply")
        require(miss in (2,9) and before.revision+miss<=LIMIT,"budget")
        for i in range(miss):
            period=before.values[0]+i+1 if before.values[0]<59990 else 20+i
            result=await exchange(p,f"RNP1 {sid} {before.revision+i} SET {period} 9")
            require(result["status"]=="ok" and "parameters" not in result,"unobserved_set")
        state=await exchange(p,prefix+"STATE")
        end=Snapshot.parse(state,sid)
        if end.head-before.head>8:
            create(journal.path/"stop",encode(["RPJ1",sid,journal.view.chain,"evicted"]))
            raise ValueError("evicted")
        events=[await exchange(p,prefix+f"READ {n}") for n in range(before.head+1,end.head+1)]
        journal.append("SET",state,events,"history")
        require(await watch(p,sid)==journal.view.snap,"resume")
        await mutation("START")
        for _ in range(5):
            await mutation("STEP")
        await mutation("CLOSE")
        return inspect(sid)


def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("record")
    for name in ("inspect","restore-demo"):
        command=sub.add_parser(name)
        command.add_argument("session")
        command.add_argument("--pin",required=name=="restore-demo")
    a=parser.parse_args()
    prior=None if a.action=="record" else inspect(a.session,a.pin)
    if a.action=="restore-demo":
        require(prior["ticks"]==6 and prior["mode"]=="STEP","requires_complete_temperature_session")
    if a.action=="inspect":
        return prior
    return asyncio.run(asyncio.wait_for(record(prior),30))


if __name__=="__main__":
    try:
        print(json.dumps(main(),separators=(",",":")))
    except (ValueError,TypeError,KeyError,EOFError,OSError,RecursionError,asyncio.TimeoutError) as exc:
        print(json.dumps(dict(scope="unknown",reason=str(exc) if type(exc) is ValueError
                              else type(exc).__name__,retry=False)))
        sys.exit(2)
