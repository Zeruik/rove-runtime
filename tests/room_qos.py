# SPDX-License-Identifier: MIT
"""Late subscription to fixed historical room pairs in the disconnected lab."""
import json
import multiprocessing as mp
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from room_parameters import guard,lab,check
from room_managed import load,PIN
from tools.rove_node import history

# Writer depth, transient writer, transient reader, expected pre-match history.
LANES={"v3":(3,False,False,[]),"t1":(1,True,True,[5]),
       "t3":(3,True,True,[3,4,5]),"mixed":(3,True,False,[])}
FIELDS={1:("temperature",1000),2:("relative_humidity",100000)}


def fixture(raw):
    load(raw)
    rows=list(history(raw.splitlines(True)))
    check([r["seq"] for r in rows]==[s for s in range(1,7) for _ in range(2)],"sequence")
    check(len({(r["kind"],r["capture"]) for r in rows})==12,"ambiguous stamps")
    cutoff=max(r["visible"] for r in rows if r["seq"]==5)
    valid=[[r["seq"] for r in rows if r["kind"]==k and
            r["visible"]-r["capture"]<8000000] for k in FIELDS]
    expired=[[r["seq"] for r in rows if r["kind"]==k and
              r["visible"]<=cutoff and cutoff-r["capture"]>=8000000] for k in FIELDS]
    check(valid==[[1,2,3,5,6]]*2 and expired==[[1,2,3,4]]*2,str((valid,expired)))
    return rows,dict(original_valid=valid,sim_join_ns=cutoff,expired_at_join=expired)


def topics(writer):
    from sensor_msgs.msg import Temperature,RelativeHumidity
    from rclpy.qos import QoSProfile,HistoryPolicy,DurabilityPolicy,ReliabilityPolicy
    for lane,(depth,offer,request,_) in LANES.items():
        transient=offer if writer else request
        qos=QoSProfile(depth=depth if writer else 8,history=HistoryPolicy.KEEP_LAST,
                       reliability=ReliabilityPolicy.RELIABLE,
                       durability=DurabilityPolicy.TRANSIENT_LOCAL if transient
                       else DurabilityPolicy.VOLATILE)
        for k,typ in ((1,Temperature),(2,RelativeHumidity)):
            yield lane,k,typ,"/rove_lab/late/"+lane+"/"+FIELDS[k][0],qos


def publish(pipe):
    guard()
    import rclpy
    rows,_=fixture((ROOT/"filter.rn1").read_bytes())
    rclpy.init(args=[])
    node=rclpy.create_node("room_history_writer",enable_rosout=False,start_parameter_services=False)
    try:
        pubs={(lane,k):(node.create_publisher(typ,name,qos),typ)
              for lane,k,typ,name,qos in topics(True)}
        for i,r in enumerate(rows):
            if i==10:
                pipe.send("sent")
                limit=time.monotonic()+12
                while not all(p.get_subscription_count()==1 for p,_ in pubs.values()):
                    check(time.monotonic()<limit,"unmatched reader")
                    rclpy.spin_once(node,timeout_sec=0.03)
                pipe.send("matched")
                lab.barrier(pipe,"release")
            k=r["kind"]
            field,scale=FIELDS[k]
            for lane in LANES:
                pub,typ=pubs[lane,k]
                msg=typ()
                msg.header.frame_id="lab"
                msg.header.stamp.sec,msg.header.stamp.nanosec=divmod(r["capture"],10**9)
                setattr(msg,field,r["value"]/scale)
                pub.publish(msg)
        pipe.send("post")
        lab.barrier(pipe,"finish")
    finally:
        node.destroy_node()
        rclpy.shutdown()


def main():
    guard()
    import rclpy
    path=ROOT/"filter.rn1"
    raw=path.read_bytes()
    rows,age=fixture(raw)
    seen={lane:[[],[]] for lane in LANES}

    def accept(msg,lane,k):
        t=msg.header.stamp
        ns=t.sec*10**9+t.nanosec
        field,scale=FIELDS[k]
        ids=[r["seq"] for r in rows if r["capture"]==ns and r["kind"]==k
             and r["value"]/scale==getattr(msg,field)]
        check(msg.header.frame_id=="lab" and len(ids)==1,"foreign sample")
        bucket=seen[lane][k-1]
        check(len(bucket)<12,"duplicate overflow")
        bucket.append(ids[0])

    ctx=mp.get_context("spawn")
    owner,peer=ctx.Pipe()
    worker=ctx.Process(target=publish,args=(peer,))
    worker.start()
    peer.close()
    reader=None
    try:
        lab.barrier(owner,"sent")
        rclpy.init(args=[])
        reader=rclpy.create_node("room_late_reader",enable_rosout=False,start_parameter_services=False)
        for lane,k,typ,name,qos in topics(False):
            reader.create_subscription(typ,name,lambda m,l=lane,j=k:accept(m,l,j),qos)
        lab.barrier(owner,"matched")

        def observe():
            end=time.monotonic()+2
            while time.monotonic()<end:
                rclpy.spin_once(reader,timeout_sec=0.02)

        observe()
        before={l:[list(b) for b in buckets] for l,buckets in seen.items()}
        owner.send("release")
        lab.barrier(owner,"post")
        observe()
        owner.send("finish")
        worker.join(5)
        check(worker.exitcode==0 and path.read_bytes()==raw,"exit or archive")
        print("RoomQoS "+json.dumps(dict(distro=lab.DIST,archive=PIN,age=age,before=before,
              cumulative=seen,window_s=2,processing="unknown",retry=False,
              original_reader_visibility="unknown"),separators=(",",":")),flush=True)
        for lane,(_,_,_,expected) in LANES.items():
            check(before[lane]==[expected]*2 and seen[lane]==[expected+[6]]*2,
                  "unexpected late history "+lane)
    finally:
        owner.close()
        if worker.is_alive():
            worker.terminate()
            worker.join(4)
        if reader is not None:
            reader.destroy_node()
            rclpy.shutdown()


if __name__=="__main__":
    main()
