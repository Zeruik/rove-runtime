# SPDX-License-Identifier: MIT
"""RBQ1 finite ordinary subscription workflow. See docs/ROOM-BURST-PLAN.md."""
import json
from pathlib import Path
from struct import Struct
import sys
from time import perf_counter_ns as clock, process_time_ns as cpu
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parent))
import room_ipc as base
from tools.room_inbox import Ordinary, Inbox, rn

ACK=Struct("!IQQQQ")
N=900
WARM=90


def rss():
    if sys.platform!="win32":
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    import ctypes as c
    class Counters(c.Structure):
        _fields_=[("size",c.c_uint32),("faults",c.c_uint32),("peak",c.c_size_t),
                  ("rest",c.c_size_t*7)]
    data=Counters()
    if not c.WinDLL("psapi").GetProcessMemoryInfo(c.c_void_p(-1),c.byref(data),c.sizeof(data)):
        raise c.WinError()
    return data.peak


def subscriber(mode):
    if mode=="A":
        return base.Reference()
    return (rn.Node if mode=="B" else Ordinary)({1:rn.Intent(),2:rn.Intent()})


def checks():
    def refused(op,err=RuntimeError):
        try:
            op()
        except err:
            return
        raise AssertionError("accepted")
    for mode in "ABC":
        q=Inbox(subscriber(mode),2)
        assert q.offer(base.LINES[0]) and q.offer(base.LINES[1])
        assert not q.offer(base.LINES[2]) and q.state=="overflow"
        refused(lambda:q.offer(base.LINES[2]))
        seen=[]
        for _ in range(2):
            q.consume(lambda n,e:seen.append((n,e)))
        assert seen==[(1,[base.EXPECTED[0]]),(2,[base.EXPECTED[1]])] and q.rejected==1
        for bad in (base.LINES[0],base.LINES[3],b"RN1 ?\n"):
            q=Inbox(subscriber(mode),3)
            for line in (base.LINES[0],bad,base.LINES[2]):
                assert q.offer(line)
            q.consume(lambda n,e:None)
            refused(lambda:q.consume(lambda n,e:None),ValueError)
            assert (q.state,q.completed,q.cancelled,q.rejected)==("invalid",1,1,1)
        for fail in (True,False):
            q=Inbox(subscriber(mode),3)
            for line in base.LINES[:3]:
                assert q.offer(line)
            calls=[]
            def callback(n,events):
                calls.append(n)
                refused(lambda:q.consume(callback))
                if fail:
                    raise ValueError("unknown outcome")
                q.cancel()
            if fail:
                refused(lambda:q.consume(callback),ValueError)
            else:
                q.consume(callback)
            refused(lambda:q.consume(callback))
            refused(lambda:q.offer(base.LINES[0]))
            assert calls==[1] and q.cancelled==2 and q.completed==int(not fail)
            assert q.unknown==(1 if fail else None)
    for intent in (rn.Intent(),rn.Intent(age=1000000),rn.Intent(delta=10),
                   rn.Intent(model="hold",predict=lambda value:(value,50))):
        original,fast=[cls({1:intent,2:rn.Intent()}) for cls in (rn.Node,Ordinary)]
        for i,line in enumerate(base.LINES):
            if i==6:
                assert original.revoke(2)==fast.revoke(2)
            assert list(map(rn.encode,original.feed(line)))==list(map(rn.encode,fast.feed(line)))
        assert original.close()==fast.close()
        refused(lambda:fast.feed(base.LINES[0]),ValueError)
    for cls in (rn.Node,Ordinary):
        sub=cls({1:rn.Intent(),2:rn.Intent()})
        sub.feed(base.LINES[0])
        refused(lambda:sub.feed(b"RN1 lab 2 1 0 0 45000\n"),ValueError)
        assert sub.closed


def receiver(channel,mode,depth,core):
    base.pin(core)
    channel.send_bytes(b"ready")
    def validate(ticket,events):
        if ticket!=j%9+1 or events!=[base.EXPECTED[j%9]]:
            raise ValueError("wrong delivery")
    for i in range(0,N+WARM,depth):
        if i==WARM:
            channel.send_bytes(b"go")
            tick=cpu()
        if i%9==0:
            q=Inbox(subscriber(mode),depth)
        arrivals=[]
        for _ in range(depth):
            raw=channel.recv_bytes(128)
            read=clock()
            assert q.offer(raw)
            arrivals.append((read,clock()))
        for j,(read,queued) in enumerate(arrivals,i):
            begin=clock()
            q.consume(validate)
            done=clock()
            channel.send_bytes(ACK.pack(j,read,queued,begin,done))
        if (i+depth)%9==0:
            assert q.completed==q.issued==9 and not q.rejected and q.unknown is None
    channel.send_bytes(Struct("!QQ").pack(cpu()-tick,rss()))


def run(mode,depth,core,path):
    ctx=base.mp.get_context("spawn")
    channel,peer=ctx.Pipe()
    p=ctx.Process(target=receiver,args=(peer,mode,depth,core))
    p.start()
    peer.close()
    rows=[]
    size=0
    try:
        assert channel.poll(10) and channel.recv_bytes()==b"ready"
        for i in range(0,N+WARM,depth):
            if i==WARM:
                assert channel.poll(1) and channel.recv_bytes()==b"go"
                tick=cpu()
                start=clock()
            sent=[]
            for j in range(i,i+depth):
                raw=base.LINES[j%9]
                sent.append(clock())
                channel.send_bytes(raw)
                if j>=WARM:
                    size+=len(raw)+ACK.size
            for j,t in enumerate(sent,i):
                if not channel.poll(1):
                    raise TimeoutError("unknown credit window, no retry")
                packet=channel.recv_bytes(ACK.size)
                end=clock()
                seq,r,en,b,d=ACK.unpack(packet)
                assert seq==j and t<=r<=en<=b<=d<=end
                if j>=WARM:
                    rows.append((t,r,en,b,d,end))
        parent=cpu()-tick
        assert channel.poll(2)
        child,peak=Struct("!QQ").unpack(channel.recv_bytes())
        p.join(3)
        assert len(rows)==N and p.exitcode==0
        with path.open("x",encoding="ascii") as f:
            for row in rows:
                print(*row,file=f)
        data=dict(os=sys.platform,core=core,mode=mode,run=path.stem,depth=depth,
                  verified=N,late=100,missing=0,duplicate=0,bytes=size,
                  wallNs=end-start,rate=round(N*10**9/(end-start)),cpuNs=parent+child,rxPeak=peak)
        for label,left,right in (("read",0,1),("offer",1,2),("queue",2,3),("service",3,4),
                                 ("delivery",0,4),("ack",0,5)):
            data[label]=base.stats([row[right]-row[left] for row in rows])
        print(json.dumps(data,separators=(",",":")),flush=True)
    finally:
        channel.close()
        if p.is_alive():
            p.kill()
        p.join(3)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    checks()
    core=base.pin()
    folder=base.ROOT/"build/room-burst"/(sys.platform+"-"+uuid4().hex)
    folder.mkdir(parents=True)
    print(folder.name,flush=True)
    for n,order in enumerate(("ABC","BCA","CAB","CBA","ACB","BAC")):
        for depth in ((1,9) if n%2==0 else (9,1)):
            for mode in order:
                run(mode,depth,core,folder/f"{n}-{depth}-{mode}.txt")
