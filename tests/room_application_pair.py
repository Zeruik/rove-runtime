# SPDX-License-Identifier: MIT
"""One outstanding sealed temperature per local application path."""
import json
import multiprocessing as mp
import os
from pathlib import Path
import resource
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from room_qos import guard,lab,check,fixture,PIN
from tools.rove_node import Node,Intent,decode
from room_lifespan import message

clock=time.monotonic_ns


def data():
    return [r for r in fixture((ROOT/"filter.rn1").read_bytes())[0] if r["kind"]==1]


def line(r):
    return "RN1 lab 1 {seq} {capture} {visible} {value}\n".format(**r).encode()


def usage(start):
    return [time.process_time_ns()-start,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss]


def endpoint(idx,send,pipe):
    guard()
    check(len(os.sched_getaffinity(0))==1,"CPU affinity")
    ros=idx in (1,2)
    rows=data()
    app=Node({1:Intent()})
    trace=[]

    def accept(payload):
        nonlocal app
        i=len(trace)
        r=rows[i-1 if i else 0]
        if ros:
            check(payload==message(Temperature,r),"temperature or order")
            payload=line(r)  # Fixed archive restores sequence and simulated visibility.
        check(dict(schema="RN1",source="lab",event="history",**decode(payload))==r,"RN1 content or order")
        event,=app.feed(payload)
        check(event["event"]==("late" if r["seq"]==4 else "measurement"),"age")
        trace.append([r["seq"],event["event"],clock()])
        if not i:
            app=Node({1:Intent()})
        pipe.send(trace[-1])

    if ros:
        import rclpy
        from rclpy.qos import QoSProfile,ReliabilityPolicy,DurabilityPolicy,HistoryPolicy
        from sensor_msgs.msg import Temperature
        rclpy.init(args=[])
        node=rclpy.create_node("pair_writer" if send else "pair_reader",
                               enable_rosout=False,start_parameter_services=False)
        qos=QoSProfile(history=HistoryPolicy.KEEP_LAST,depth=1,
                       reliability=ReliabilityPolicy.RELIABLE,durability=DurabilityPolicy.VOLATILE)
        topic="/rove_lab/application/trial"+str(idx)
        if send:
            pub=node.create_publisher(Temperature,topic,qos)
            deadline=clock()+10000000000
            while pub.get_subscription_count()!=1:
                check(clock()<deadline,"match unknown")
                rclpy.spin_once(node,timeout_sec=0.02)
        else:
            node.create_subscription(Temperature,topic,accept,qos)
    try:
        for i,r in enumerate([rows[0]]+rows):
            if i<2:
                if send:
                    lab.barrier(pipe,"ready")
                else:
                    pipe.send("ready")
            if i==1:
                start=time.process_time_ns()
            if send:
                begin=clock()
                if ros:
                    pub.publish(message(Temperature,r))
                else:
                    pipe.send_bytes(line(r))
                check(pipe.poll(3),"ack unknown")
                seq,event,end=pipe.recv()
                ack=clock()
                check(seq==r["seq"] and begin<=end<=ack,"ack identity or clock")
                if i:
                    trace.append([seq,event,end-begin,ack-begin])
            else:
                deadline=clock()+12000000000
                while len(trace)==i:
                    check(clock()<deadline,"reader unknown")
                    if ros:
                        rclpy.spin_once(node,timeout_sec=0.05)
                    elif pipe.poll(0.05):
                        accept(pipe.recv_bytes(128))
        cost=usage(start)
        if send:
            check(pipe.poll(3),"missing reader resources")
            receiver=pipe.recv()
            pipe.send("close")
            check(rows==data(),"archive")
            print("RoomPair "+json.dumps(dict(distro=lab.DIST,trial=idx,mode="ros" if ros else "pipe",
                  cpu=next(iter(os.sched_getaffinity(0))),archive=PIN,trace=trace,
                  sender=cost,receiver=receiver,original_processing="unknown",retry=False),
                  separators=(",",":")),flush=True)
        else:
            pipe.send(cost)
            lab.barrier(pipe,"close")
    except Exception:
        print("RoomPartial",lab.DIST,idx,send,trace,"stop without retry",flush=True)
        raise
    finally:
        if ros:
            node.destroy_node()
            rclpy.shutdown()


if __name__=="__main__":
    guard()
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    ctx=mp.get_context("spawn")
    for idx in range(4):
        a,b=ctx.Pipe()
        workers=[ctx.Process(target=endpoint,args=(idx,send,p)) for send,p in ((False,a),(True,b))]
        for w in workers:
            w.start()
        a.close()
        b.close()
        try:
            for w in workers:
                w.join(21)
                check(w.exitcode==0,"incomplete trial")
        finally:
            for w in workers:
                if w.is_alive():
                    w.terminate()
                    w.join(3)
