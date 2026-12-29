#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Local software surface replay with two disposable supervisor generations."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from panel_contract import AGE, Grant
from visibility import Display, ROOT, clock, exchange

MS = 1_000_000
RESET = 300*MS
END = 1300*MS
CASES = ("healthy", "pause", "exit", "back", "forward", "uncertain", "revoke")


def trace():
    src = ROOT/"evidence"/"guard-linux.jsonl"
    row = next(r for r in map(json.loads,src.read_text(encoding="utf8").splitlines())
               if r["policy"]=="owner" and r["child"]["wake"]=="ordinary")
    paints = [(w[4],w[1],w[3]) for w in row["writes"] if w[0]=="paint"]
    if len(paints)!=47 or any(v[2]!=v[1]+AGE for _,_,v in paints):
        raise ValueError("fixture")
    return paints


def sleep_until(instant):
    remaining=instant-clock()
    if remaining>0:
        time.sleep(remaining/1e9)


def sync():
    for _ in range(8):
        if input()!="sync":
            raise ValueError("sync")
        print("S",clock(),flush=True)


def newer_ready(pending, topic, seq, now):
    """A snapshot cannot replace a newer input already due on this topic."""
    return any(at <= now and k == topic and v[0] > seq for at,k,v in pending)


def supervisor(case):
    # A single-thread process. No independent cleanup in this process while asleep.
    paints=trace()
    sync()
    epoch,generation=map(int,input().split())
    start,stop=(0,RESET) if generation==1 else (RESET,END)
    pending=[x for x in paints if start<=x[0]<stop]
    due={}
    sent=0
    while pending or due:
        target=min([stop]+list(due.values())+([pending[0][0]] if pending else []))
        sleep_until(epoch+target)
        now=clock()-epoch
        if now>=stop:
            break
        for topic,deadline in list(due.items()):
            if deadline<=now:
                print("C",topic,flush=True)
                del due[topic]
        while pending and pending[0][0]<=now:
            _,topic,v=pending.pop(0)
            dispatch = clock()-epoch
            if dispatch >= v[2] or newer_ready(pending, topic, v[0], dispatch):
                continue
            print("P",topic,*v,flush=True)
            due[topic]=v[2]
            sent+=1
            if generation!=1 or sent!=2 or case=="healthy":
                continue
            if case=="pause":
                begin=clock()-epoch
                time.sleep(.160)
                print("B",begin,clock()-epoch,flush=True)
                break
            if case=="exit":
                os._exit(7)
            if case=="revoke":
                print("R",flush=True)
            else:
                # Inject a local diagnostic clock mapping fault, never change OS time.
                actual=clock()-epoch
                shift={"forward":100*MS,"back":-100*MS,"uncertain":0}[case]
                radius=75*MS if case=="uncertain" else 0
                print("F",actual,actual+shift-radius,actual+shift+radius,flush=True)
            pending.clear()
            due.clear()
            break
    print("Z",flush=True)
    sync()


def start(case):
    proc=subprocess.Popen([sys.executable,"-I","-B",str(Path(__file__).resolve()),case,"--child"],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    timer=threading.Timer(12,proc.kill)
    timer.start()
    return proc,timer


def trial(case,policy):
    sizes=dict(sync=0,frames=0,control=0)
    children=[]
    app=None
    gate=Grant()
    schedule=trace()
    states=[]
    checks=[]
    clocks=[]
    block=[]
    codes=[]
    cpu= time.process_time_ns()
    try:
        for _ in range(2):
            children.append(start(case))
            clocks.append([exchange(children[-1][0],sizes)])
        epoch=clock()+75*MS
        app=Display(epoch,policy)
        for generation,(proc,_) in enumerate(children,1):
            floor=0 if generation==1 else RESET
            sleep_until(epoch+floor)
            opened=app.now()
            if not gate.open(generation,max(floor,opened)):
                raise RuntimeError("reopen")
            states.append([opened,generation,gate.state,"open"])
            before=clocks[generation-1][0]
            lower=max(a for a,b in before)
            upper=min(b for a,b in before)
            if lower>upper:
                raise RuntimeError("inconsistent calibration")
            if generation==2:
                for old,kind in [(1,"live"),(2,"live"),(2,"history")]:
                    stamp=40*MS
                    at=app.now()
                    result=gate.check(old,"t",1,stamp,stamp+AGE,at,at,kind)
                    checks.append([at,old,"t",1,result])
                    if result=="accept":
                        raise RuntimeError("replay accepted")
            # The fixture captures are defined on the receiver's schedule.
            # Offset uncertainty affects dispatch and stall brackets, not this epoch.
            command=f"{epoch-(lower+upper)//2} {generation}\n".encode()
            proc.stdin.write(command)
            proc.stdin.flush()
            sizes["control"]+=len(command)
            while True:
                line=proc.stdout.readline(256)
                at=app.now()
                if not line:
                    gate.fault()
                    reason="disconnect"
                    break
                op,*args=line.decode("ascii").split()
                sizes["frames" if op in ("P","C") else "control"]+=len(line)
                if op=="Z":
                    reason="end"
                    if gate.state=="active":
                        gate.drop()
                    break
                if op=="B":
                    block=list(map(int,args))
                elif op=="P":
                    topic=args[0]
                    seq,stamp,due=map(int,args[1:4])
                    previous=gate.state
                    decision=gate.check(generation,topic,seq,stamp,due,at,at)
                    if previous != gate.state:
                        states.append([at,generation,gate.state,"admission"])
                    if decision=="accept" and newer_ready(schedule, topic, seq, at):
                        decision="superseded"
                    if decision=="accept":
                        if not app.paint(topic,seq,stamp,due,float(args[4])):
                            decision="refused"
                    if gate.state=="unknown":
                        app.blank("t")
                        app.blank("h")
                    checks.append([at,generation,topic,seq,decision])
                elif op=="C":
                    app.blank(args[0])
                elif op in ("F","R"):
                    if op=="R":
                        gate.drop()
                    else:
                        reference,lo,hi=map(int,args)
                        gate.validate_mapping(reference,lo,hi)
                        if gate.state!="unknown":
                            raise ValueError("fault undetected")
                    states.append([at,generation,gate.state,op,*map(int,args)])
                    app.blank("t")
                    app.blank("h")
                else:
                    raise ValueError("protocol")
            states.append([at,generation,gate.state,reason])
            app.blank("t")
            app.blank("h")
            if reason=="end":
                clocks[generation-1].append(exchange(proc,sizes))
            codes.append(proc.wait(timeout=2))
            if codes[-1]!=(7 if case=="exit" and generation==1 else 0):
                raise RuntimeError("unexpected exit")
        sleep_until(epoch+END)
    finally:
        if app:
            app.close()
        for proc,timer in children:
            timer.cancel()
            timer.join()
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            proc.stdin.close()
            proc.stdout.close()
    return dict(case=case,policy=policy,clock_ns=clocks,states=states,decisions=checks,
                block=block,exit_codes=codes,writes=app.events,samples=app.samples,
                ipc_B=sizes,parent_cpu_ns=time.process_time_ns()-cpu,
                final="closed",usage="diagnostic_replay_only",release=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case",choices=CASES)
    parser.add_argument("--child",action="store_true",help=argparse.SUPPRESS)
    parser.add_argument("--policy",choices=("owner","deadline"),default="deadline")
    args=parser.parse_args()
    if args.child:
        supervisor(args.case)
    else:
        print(json.dumps(trial(args.case,args.policy),separators=(",",":"),allow_nan=False))


if __name__=="__main__":
    main()
