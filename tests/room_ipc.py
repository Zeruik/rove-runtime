# SPDX-License-Identifier: MIT
"""RIP1 bounded synthetic RN1 local IPC comparison. See docs/ROOM-IPC-PLAN.md."""
import json
import multiprocessing as mp
import os
from pathlib import Path
from struct import Struct
import sys
from time import perf_counter_ns as clock, process_time_ns as cpu, sleep
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools import rove_node as rn

ACK=Struct("!IQQ")
WARM=90
N=1800
DATA=((1,1,0,1,21000),(2,1,0,1,45000),(1,2,10,11,21100),
      (1,3,20,21,21200),(2,2,20,21,45100),(1,4,30,38,21300),
      (1,5,40,41,21400),(2,3,40,41,45200),(1,6,50,51,21500))
LINES=[f"RN1 lab {k} {s} {t*10**6} {v*10**6} {x}\n".encode() for k,s,t,v,x in DATA]
EXPECTED=[dict(schema="RN1",source="lab",kind=k,seq=s,capture=t*10**6,
               visible=v*10**6,at=v*10**6,value=x,unit="mC" if k==1 else "m%RH",
               event="late" if i==5 else "measurement") for i,(k,s,t,v,x) in enumerate(DATA)]


def pin(core=None):
    if sys.platform=="win32":
        import ctypes as c
        api=c.WinDLL("kernel32",use_last_error=True)
        mask=c.c_size_t()
        system=c.c_size_t()
        handle=c.c_void_p(-1)
        if not api.GetProcessAffinityMask(handle,c.byref(mask),c.byref(system)):
            raise c.WinError()
        if core is None:
            core=(mask.value & -mask.value).bit_length()-1
        if not api.SetProcessAffinityMask(handle,c.c_size_t(1<<core)):
            raise c.WinError()
        assert api.GetProcessAffinityMask(handle,c.byref(mask),c.byref(system)) and mask.value==1<<core
    else:
        if core is None:
            core=min(os.sched_getaffinity(0))
        os.sched_setaffinity(0,{core})
        assert os.sched_getaffinity(0)=={core}
    return core


class Reference:
    def __init__(self):
        self.last={}
        self.now=0

    def feed(self,line):
        m=rn.decode(line)
        k=m["kind"]
        s,t=self.last.get(k,(0,-1))
        if k not in (1,2) or m["seq"]!=s+1 or m["capture"]<=t or m["visible"]<self.now:
            raise ValueError("sequence or time")
        self.now=m["visible"]
        self.last[k]=(m["seq"],m["capture"])
        event="measurement" if self.now-m["capture"]<8000000 else "late"
        return [dict(schema="RN1",source="lab",event=event,at=self.now,**m)]


def receive(pipe,mode,core,fault):
    pin(core)
    pipe.send_bytes(b"ready")
    for i in range(WARM+N):
        if i==WARM:
            tick=cpu()
            pipe.send_bytes(b"go")
        raw=pipe.recv_bytes(128)
        read=clock()
        j=i%9
        if j==0:
            sub=Reference() if mode=="ref" else rn.Node({1:rn.Intent(),2:rn.Intent()})
        try:
            result=sub.feed(raw)
        except ValueError:
            pipe.send_bytes(b"reject")
            return
        if result!=[EXPECTED[j]]:
            raise RuntimeError("callback mismatch")
        done=clock()
        if i==1 and fault=="disconnect":
            return
        if i==1 and fault=="withhold":
            sleep(3)
            return
        pipe.send_bytes(ACK.pack(i,read,done))
    pipe.send_bytes(str(cpu()-tick).encode())


def stats(items):
    a=sorted(items)
    return [a[(len(a)*p+99)//100-1] for p in (50,95,99)]


def trial(mode,core,fault,log):
    ctx=mp.get_context("spawn")
    pipe,other=ctx.Pipe()
    p=ctx.Process(target=receive,args=(other,mode,core,fault))
    start=clock()
    p.start()
    other.close()
    rows=[]
    size=0
    try:
        assert pipe.poll(10) and pipe.recv_bytes()==b"ready"
        startup=clock()-start
        for i in range(WARM+N):
            if i==WARM:
                assert pipe.poll(1) and pipe.recv_bytes()==b"go"
                tick=cpu()
                begin=clock()
            line=LINES[i%9]
            if i==1:
                line={"duplicate":LINES[0],"gap":LINES[3],"malformed":b"RN1 ?\n"}.get(fault,line)
            sent=clock()
            pipe.send_bytes(line)
            try:
                reply=pipe.recv_bytes(64) if pipe.poll(1) else b"unknown_timeout"
            except EOFError:
                reply=b"unknown_eof"
            end=clock()
            if len(reply)!=ACK.size:
                status=reply.decode()
                print(json.dumps(dict(os=sys.platform,mode=mode,fault=fault,
                      acknowledged=i,status=status,elapsedNs=end-sent,retry=False)),flush=True)
                expected={"disconnect":"unknown_eof","withhold":"unknown_timeout"}.get(fault,"reject")
                assert fault and i==1 and status==expected
                return
            index,read,done=ACK.unpack(reply)
            assert index==i and sent<=read<=done<=end
            if i>=WARM:
                rows.append((sent,read,done,end))
                size+=len(line)+len(reply)
        parent=cpu()-tick
        assert not fault and len(rows)==N and pipe.poll(1)
        child=int(pipe.recv_bytes())
        p.join(3)
        assert p.exitcode==0
        with log.open("x",encoding="ascii") as f:
            for row in rows:
                print(*row,file=f)
        print(json.dumps(dict(os=sys.platform,mode=mode,core=core,run=log.stem,classified=N,
              simulatedTimely=1600,late=200,bytes=size,startupNs=startup,wallNs=end-begin,
              parentCpuNs=parent,childCpuNs=child,rate=round(N*10**9/(end-begin)),
              readNs=stats([b-a for a,b,c,d in rows]),dispatchNs=stats([c-b for a,b,c,d in rows]),
              endToEndNs=stats([c-a for a,b,c,d in rows]),ackNs=stats([d-a for a,b,c,d in rows]))),flush=True)
    finally:
        pipe.close()
        if p.is_alive() and fault=="withhold":
            p.terminate()
        p.join(3)
        if p.is_alive():
            p.kill()
            p.join(3)
            raise RuntimeError("shutdown timeout")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    core=pin()
    folder=ROOT/"build/room-ipc"/(sys.platform+"-"+uuid4().hex)
    folder.mkdir(parents=True)
    print(folder.name,flush=True)
    for i,m in enumerate("ABBAABBA"):
        trial("ref" if m=="A" else "rove",core,None,folder/f"{i}{m}.txt")
    for mode in ("ref","rove"):
        for fault in ("duplicate","gap","malformed","disconnect","withhold"):
            trial(mode,core,fault,None)
