# SPDX-License-Identifier: MIT
"""Two disposable writer processes, a late reader and an independent RN1 archive."""
import json
import multiprocessing as mp
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from room_qos import guard,lab,check,fixture,PIN,FIELDS

NS=10**9
SPANS={"short":NS//2,"long":60*NS}


def endpoints(role,writer):
    from sensor_msgs.msg import Temperature,RelativeHumidity
    from rclpy.duration import Duration
    from rclpy.qos import QoSProfile,HistoryPolicy,DurabilityPolicy,ReliabilityPolicy
    for lane,span in SPANS.items():
        for k,typ in ((1,Temperature),(2,RelativeHumidity)):
            qos=QoSProfile(history=HistoryPolicy.KEEP_LAST,depth=4,
                           reliability=ReliabilityPolicy.RELIABLE,
                           durability=DurabilityPolicy.TRANSIENT_LOCAL)
            if writer:
                qos.lifespan=Duration(nanoseconds=span)
                check(qos.lifespan.nanoseconds==span,"unsupported lifespan")
            key=role+"_"+lane+"_"+FIELDS[k][0]
            yield key,k,typ,"/rove_lab/span/"+key,qos


def message(typ,r):
    m=typ()
    m.header.frame_id="lab"
    m.header.stamp.sec,m.header.stamp.nanosec=divmod(r["capture"],NS)
    field,scale=FIELDS[r["kind"]]
    setattr(m,field,r["value"]/scale)
    return m


def writer(role,pipe):
    guard()
    import rclpy
    rows,_=fixture((ROOT/"filter.rn1").read_bytes())
    rclpy.init(args=[])
    node=rclpy.create_node("span_"+role,enable_rosout=False,start_parameter_services=False)
    try:
        pubs=[(node.create_publisher(t,name,q),t,k) for _,k,t,name,q in endpoints(role,True)]
        pipe.send("ready")
        lab.barrier(pipe,"start")

        def send(ids):
            start=time.monotonic_ns()
            for r in rows:
                if r["seq"] in ids:
                    for p,t,k in pubs:
                        if k==r["kind"]:
                            p.publish(message(t,r))
            pipe.send((start,time.monotonic_ns()))

        send((4,5))
        if role=="live":
            lab.barrier(pipe,"joined")
            limit=time.monotonic()+8
            while not all(p.get_subscription_count()==1 for p,_,_ in pubs):
                check(time.monotonic()<limit,"live match unknown")
                rclpy.spin_once(node,timeout_sec=0.02)
            pipe.send("matched")
            lab.barrier(pipe,"post")
            send((6,))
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
    ctx=mp.get_context("spawn")
    pipes,workers,seen,readers={},{},{},{}
    reader=None
    epoch=time.monotonic_ns()
    now=lambda:time.monotonic_ns()-epoch

    def bounds(role):
        check(pipes[role].poll(10),"unknown publication")
        return [v-epoch for v in pipes[role].recv()]

    def callback(key,k):
        def accept(m):
            stamp=now()
            ids=[r["seq"] for r in rows if r["kind"]==k and message(type(m),r)==m]
            check(len(ids)==1 and len(seen[key])<8,"content or capacity")
            seen[key].append([ids[0],stamp])
        return accept

    try:
        for role in ("live","ended"):
            pipes[role],peer=ctx.Pipe()
            workers[role]=ctx.Process(target=writer,args=(role,peer))
            workers[role].start()
            peer.close()
        for p in pipes.values():
            lab.barrier(p,"ready")
        for p in pipes.values():
            p.send("start")
        published={role:bounds(role) for role in pipes}
        workers["ended"].join(5)
        check(workers["ended"].exitcode==0,"writer exit unknown")
        exited=now()
        time.sleep(1)
        join=now()
        rclpy.init(args=[])
        reader=rclpy.create_node("span_reader",enable_rosout=False,start_parameter_services=False)
        for role in pipes:
            for key,k,t,name,q in endpoints(role,False):
                seen[key]=[]
                readers[key]=name
                reader.create_subscription(t,name,callback(key,k),q)
        live=pipes["live"]
        live.send("joined")
        lab.barrier(live,"matched")
        matched=now()

        def observe():
            end=now()+2*NS
            while now()<end:
                rclpy.spin_once(reader,timeout_sec=0.01)

        observe()
        release=now()
        live.send("post")
        post=bounds("live")
        observe()
        counts={key:reader.count_publishers(name) for key,name in readers.items()}
        end=now()
        live.send("finish")
        workers["live"].join(5)
        check(workers["live"].exitcode==0 and path.read_bytes()==raw,"exit or archive")
        print("RoomSpan "+json.dumps(dict(distro=lab.DIST,archive=PIN,age=age,span_ns=SPANS,
              publish_ns=published,exit_observed_ns=exited,join_ns=join,match_ns=matched,
              release_ns=release,post_ns=post,end_ns=end,callbacks=seen,writers=counts,
              processing="unknown",retry=False,unchanged=True),separators=(",",":")),flush=True)
        check(all(join-b>SPANS["short"] and end-a<SPANS["long"]
                  for a,b in published.values()),"inconclusive time bounds")
        for key,items in seen.items():
            active=key.startswith("live_")
            check(counts[key]==int(active),"writer availability "+key)
            expected=[4,5] if key.startswith("live_long_") else []
            check([i for i,t in items if t<release]==expected,"history "+key)
            check([i for i,t in items if t>=release]==([6] if active else []),"post "+key)
    finally:
        for p in pipes.values():
            p.close()
        for w in workers.values():
            if w.is_alive():
                w.terminate()
                w.join(4)
        if reader is not None:
            reader.destroy_node()
            rclpy.shutdown()


if __name__=="__main__":
    main()
