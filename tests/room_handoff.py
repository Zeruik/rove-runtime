# SPDX-License-Identifier: MIT
"""RWH1 bounded room workflow. No network, external tools or hardware."""
import json
import os
from pathlib import Path
import sys
from time import sleep, perf_counter_ns as clock, process_time_ns as cpu
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parent))
from room_burst import Inbox, subscriber, rss, ACK, base

WARM=10
COUNT=60


class Credits:
    """Do not refill the window until all outstanding ACKs match."""
    def __init__(self):
        self.sent=self.confirmed=0

    def reserve(self):
        if self.sent==9:
            return False
        self.sent+=1
        return True

    def accept(self,index):
        if index!=self.confirmed or index>=self.sent:
            raise ValueError("stale, duplicate or unsolicited ACK")
        self.confirmed+=1


def receive(source,out,mode,case,core,sent):
    base.pin(core)
    out.send_bytes(b"ready")
    tick=cpu()
    t=clock()
    assert source.recv_bytes(8)==b"start"
    out.send_bytes(json.dumps([clock()-t,cpu()-tick]).encode())
    early=case in ("eof","exit")
    for w in range(1 if early else WARM+COUNT):
        if w==WARM:
            out.send_bytes(b"go")
            tick=cpu()
        inbox=Inbox(subscriber("B"),9)
        def check(ticket,events):
            assert ticket==j+1 and events==[base.EXPECTED[j]]
            if j==2 and case=="slow":
                sleep(.001)
        step=9 if mode=="W" else 1
        for offset in range(0,9,step):
            arrivals=[]
            for _ in range(step):
                try:
                    line=source.recv_bytes(128)
                except EOFError:
                    inbox.cancel()
                    assert case=="eof" and inbox.issued==3
                    assert inbox.cancelled==(3 if mode=="W" else 0)
                    return
                read=clock()
                assert inbox.offer(line)
                arrivals.append((read,clock()))
            for j,(read,queued) in enumerate(arrivals,offset):
                begin=clock()
                inbox.consume(check)
                done=clock()
                if case=="exit" and j==2:
                    assert sent.wait(2)  # all nine written before injected exit
                    os._exit(43)
                out.send_bytes(ACK.pack(w*9+j,read,queued,begin,done))
        assert inbox.completed==9 and inbox.unknown is None and inbox.rejected==0
    out.send_bytes(json.dumps([cpu()-tick,rss()]).encode())


def timed(pipe):
    if not pipe.poll(1):
        raise TimeoutError("unknown ACK, no retry")
    return pipe.recv_bytes(128)


def trial(mode,case,core,path):
    ctx=base.mp.get_context("spawn")
    source,send=ctx.Pipe(False)
    reply,out=ctx.Pipe(False)
    sent=ctx.Event() if case=='exit' else None
    p=ctx.Process(target=receive,args=(source,out,mode,case,core,sent))
    p.start()
    source.close()
    out.close()
    data=dict(os=sys.platform,core=core,run=path.stem,mode=mode,case=case)
    history=[]
    total=0
    early=case in ("eof","exit")
    try:
        assert reply.poll(10) and reply.recv_bytes()==b"ready"
        if not early:
            sleep(.2)
        send.send_bytes(b"start")
        idle,idle_cpu=json.loads(timed(reply))
        for w in range(1 if early else WARM+COUNT):
            if w==WARM:
                assert timed(reply)==b"go"
                tick=cpu()
                start=clock()
            window=Credits()
            stamps=[]
            for j,raw in enumerate(base.LINES):
                if case=="eof" and j==3:
                    send.close()
                    break
                if case=="sparse" and j in (3,6):
                    sleep(.001)
                assert window.reserve()
                stamps.append(clock())
                send.send_bytes(raw)
                if w>=WARM:
                    total+=len(raw)+ACK.size
            if sent is not None:
                sent.set()
            if case!="eof":
                assert not window.reserve()
            for t in stamps:
                try:
                    packet=timed(reply)
                except EOFError:
                    if not early:
                        raise
                    break
                end=clock()
                idx,r,en,b,d=ACK.unpack(packet)
                window.accept(idx-w*9)
                assert t<=r<=en<=b<=d<=end
                if w>=WARM:
                    history.append((t,r,en,b,d,end))
            if early:
                p.join(3)
                assert p.exitcode==(43 if case=="exit" else 0)
                expected=2 if case=="exit" else 3 if mode=="I" else 0
                assert window.confirmed==expected
                data.update(confirmed=window.confirmed,unknown=window.sent-window.confirmed,
                            unsent=9-window.sent,exit=p.exitcode,retry=False)
                return data
            assert window.confirmed==9
        parent=cpu()-tick
        child,peak=json.loads(timed(reply))
        p.join(3)
        assert p.exitcode==0 and len(history)==COUNT*9
        with path.open("x",encoding="ascii") as f:
            for row in history:
                print(*row,file=f)
        data.update(verified=len(history),late=COUNT,bytes=total,idle=idle,idleCpu=idle_cpu,
                    cpuNs=parent+child,rxPeak=peak,rate=round(len(history)*10**9/(end-start)),
                    wallNs=end-start,creditStops=COUNT,unknown=0)
        for label,i,j in (("read",0,1),("queue",2,3),("service",3,4),
                          ("delivery",0,4),("ack",0,5)):
            data[label]=base.stats([row[j]-row[i] for row in history])
        return data
    finally:
        send.close()
        reply.close()
        if p.is_alive():
            p.kill()
        p.join(3)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    credit=Credits()
    assert credit.reserve()
    credit.accept(0)
    for stale in (0,1):
        try:
            credit.accept(stale)
        except ValueError:
            continue
        raise AssertionError("invalid ACK accepted")
    core=base.pin()
    root=base.ROOT/"build/room-handoff"/(sys.platform+"-"+uuid4().hex)
    root.mkdir(parents=True)
    print(root.name,flush=True)
    with (root/"run.jsonl").open("x",encoding="ascii") as log:
        for case in ("eof","exit","sparse","burst","slow"):
            for n,order in enumerate(("WI",) if case in ("eof","exit") else ("WI","IW","IW","WI")):
                for mode in order:
                    path=root/f"{case}-{n}-{mode}.txt"
                    entry=trial(mode,case,core,path)
                    print(json.dumps(entry,separators=(",",":")),file=log,flush=True)
            print("checked",case,flush=True)
