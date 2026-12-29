# SPDX-License-Identifier: MIT
"""Read-only projection of two sealed RPJ1 histories in the fixed ROS 2 lab."""
import json
import multiprocessing as mp
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from room_parameters import guard, KEYS, lab, check

TOPIC="/rove_room_history/parameter_events"
SOURCE="/lab/room"
EXPECTED=[[[KEYS[0],10]],[[KEYS[0],20],[KEYS[1],9]]]


def project(events):
    check(len(events)==2,"gap")
    values=[100,8]
    result=[]
    for i,(row,rev) in enumerate(zip(events,(1,6)),1):
        check(row["index"]==i and row["revision"]==rev and row["before"]==values
              and row["delivery"]=="live","order or chain")
        after=row["after"]
        check(len(after)==2 and all(type(x) is int for x in after),"types")
        result.append([[name,new] for name,old,new in zip(KEYS,values,after) if old!=new])
        values=after
    check(result==EXPECTED,"wrong source values")
    return result


def send(pipe):
    guard()
    import rclpy
    from rcl_interfaces.msg import ParameterEvent, Parameter, ParameterValue
    traces=json.loads((ROOT/"events.json").read_bytes())
    check(len(traces)==2,"sessions")
    rclpy.init(args=[])
    node=rclpy.create_node("room_history_projection",enable_rosout=False,start_parameter_services=False)
    try:
        pub=node.create_publisher(ParameterEvent,TOPIC,8)
        deadline=time.monotonic()+10
        while pub.get_subscription_count()!=1:
            check(time.monotonic()<deadline,"subscriber unknown")
            rclpy.spin_once(node,timeout_sec=.05)
        for events in traces:
            for batch in project(events):
                msg=ParameterEvent(node=SOURCE)
                msg.changed_parameters=[
                    Parameter(name=k,value=ParameterValue(type=2,integer_value=v)) for k,v in batch]
                pub.publish(msg)
        lab.barrier(pipe,"read")
    finally:
        node.destroy_node()
        rclpy.shutdown()
        pipe.close()


def observe(*,compare_origin=False):
    guard()
    import rclpy
    from rcl_interfaces.msg import ParameterEvent
    from rclpy.serialization import serialize_message
    ctx=mp.get_context("spawn")
    owner,peer=ctx.Pipe()
    worker=ctx.Process(target=send,args=(peer,))
    worker.start()
    peer.close()
    rclpy.init(args=[])
    node=rclpy.create_node("room_history_observer",enable_rosout=False,start_parameter_services=False)
    received=[]
    encoded=[]

    def read(msg):
        check(msg.node==SOURCE and (msg.stamp.sec,msg.stamp.nanosec)==(0,0),"source or stamp")
        check(not msg.new_parameters and not msg.deleted_parameters,"unexpected change kind")
        check(all(p.value.type==2 for p in msg.changed_parameters),"integer")
        received.append([[p.name,p.value.integer_value] for p in msg.changed_parameters])
        encoded.append(serialize_message(msg))

    try:
        node.create_subscription(ParameterEvent,TOPIC,read,8)
        deadline=time.monotonic()+14
        while len(received)<4:
            if time.monotonic()>=deadline or not worker.is_alive():
                raise RuntimeError("receipt unknown after %d events, no retry"%len(received))
            rclpy.spin_once(node,timeout_sec=.05)
        owner.send("read")
        worker.join(5)
        check(worker.exitcode==0,"publisher exit")
        rclpy.spin_once(node,timeout_sec=.1)
        check(received==EXPECTED*2 and encoded[:2]==encoded[2:],"projection or duplicate")
        print("ParameterEvent "+json.dumps(dict(distro=lab.DIST,source=SOURCE,
              sessionsStaged=2,localRevisions=[1,6],received=received,
              uniquePayloads=len(set(encoded)),sessionFromMessage="unknown",stamp="unknown",
              freshness="unknown",current=False,retry=False),separators=(",",":")),flush=True)
        if compare_origin:
            from room_event_origin import exercise
            report=exercise(received,(ROOT/"events.origin").read_bytes(),(ROOT/"events.ref").read_bytes())
            sizes=[len(buf) for buf in encoded]
            print("EventOrigin "+json.dumps(dict(report,distro=lab.DIST,bodyBytes=sizes,
                  ordinaryBytes=sum(sizes),combinedBytes=sum(sizes)+report["sidecarBytes"]+
                  report["referenceBytes"]),separators=(",",":")),flush=True)
    finally:
        owner.close()
        if worker.is_alive():
            worker.terminate()
            worker.join(4)
        node.destroy_node()
        rclpy.shutdown()
