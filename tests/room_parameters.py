# SPDX-License-Identifier: MIT
"""Isolated ROS 2 GetParameters view of one sealed Rove room configuration."""
import json
import multiprocessing as mp
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
import room_nodes as lab
from room_nodes import check

SERVICE="/rove_room_history/get_parameters"
KEYS=("room.period_ms","room.max_age_ms","room.samples","room.scope")
REQUESTS=([KEYS[1],KEYS[0],"room.missing",KEYS[1],KEYS[3]],[KEYS[2]],[KEYS[0],KEYS[2]])
EXPECTED=([(2,9),(2,20),(0,None),(2,9),(4,"closed_history")],[(2,12)],[(2,20),(2,12)])


def typed(snapshot,names):
    check(snapshot["mode"]=="PAIR" and snapshot["ticks"]==6 and snapshot["samples"]==12
          and snapshot["scope"]=="closed_history" and snapshot["current"] is False
          and snapshot["source"]=="/lab/room" and snapshot["schema"]=="RPJ1","snapshot")
    values=(*snapshot["values"],snapshot["samples"])
    check(len(values)==3 and all(type(n) is int for n in values) and
          8<=values[0]<=60000 and 1<=values[1]<=60000,"parameter types")
    fields=dict(zip(KEYS,[(2,n) for n in values]+[(4,snapshot["scope"])]))
    check(len(names)<=8,"request bound")
    return [fields.get(name,(0,None)) for name in names]


def guard():
    lab.isolation()
    check(not lab.LEGACY,"ROS 2 required")


def server(pipe):
    guard()
    import rclpy
    from rcl_interfaces.srv import GetParameters
    from rcl_interfaces.msg import ParameterDescriptor, ParameterValue
    snapshot=json.loads((ROOT/"room.json").read_bytes())
    rclpy.init(args=[])
    node=rclpy.create_node("rove_room_history",enable_rosout=False,start_parameter_services=False)
    for name,(_,value) in zip(KEYS,typed(snapshot,KEYS)):
        node.declare_parameter(name,value,ParameterDescriptor(read_only=True),ignore_override=True)
        check(node.describe_parameter(name).read_only,"descriptor")
    calls=[]

    def respond(request,response):
        calls.append(list(request.names))
        check(len(calls)<=3 and calls[-1]==REQUESTS[len(calls)-1],"unexpected request")
        if len(calls)==2:
            pipe.send("entered")
            lab.barrier(pipe,"release")
        for name in request.names:
            # Expose only the four pinned names, preserving order and missing positions.
            param = node.get_parameter(name).get_parameter_value() if name in KEYS else ParameterValue()
            response.values.append(param)
        return response

    try:
        node.create_service(GetParameters,SERVICE,respond)
        until=time.monotonic()+25
        while len(calls)<3:
            check(time.monotonic()<until,"server deadline")
            rclpy.spin_once(node,timeout_sec=.1)
        pipe.send(len(calls))
        lab.barrier(pipe,"done")
    finally:
        node.destroy_node()
        rclpy.shutdown()
        pipe.close()


def main():
    guard()
    import rclpy
    from rcl_interfaces.srv import GetParameters
    from rcl_interfaces.msg import ParameterType
    check((ParameterType.PARAMETER_NOT_SET,ParameterType.PARAMETER_INTEGER,
           ParameterType.PARAMETER_STRING)==(0,2,4),"installed types")
    data=ROOT/"room.json"
    before=data.read_bytes()
    context=mp.get_context("spawn")
    owner,peer=context.Pipe()
    worker=context.Process(target=server,args=(peer,))
    worker.start()
    peer.close()
    rclpy.init(args=[])
    node=rclpy.create_node("rove_room_reader",enable_rosout=False,start_parameter_services=False)
    try:
        client=node.create_client(GetParameters,SERVICE)
        check(client.wait_for_service(timeout_sec=10),"unavailable")

        def send(index):
            request=GetParameters.Request()
            request.names=REQUESTS[index]
            return client.call_async(request)

        def read(index):
            future=send(index)
            rclpy.spin_until_future_complete(node,future,timeout_sec=5)
            check(future.done() and not future.cancelled(),"missing reply")
            values=future.result().values
            actual=[(x.type,x.integer_value if x.type==2 else x.string_value if x.type==4 else None)
                    for x in values]
            check(actual==EXPECTED[index],"typed response")
            return actual

        first=read(0)
        held=send(1)
        lab.barrier(owner,"entered")
        rclpy.spin_until_future_complete(node,held,timeout_sec=.05)
        check(not held.done() and not held.cancelled(),"premature completion")
        client.remove_pending_request(held)
        held.cancel()
        check(held.cancelled(),"local cancellation")
        owner.send("release")
        last=read(2)
        check(owner.poll(5) and owner.recv()==3 and held.cancelled(),"server accounting")
        owner.send("done")
        worker.join(5)
        check(worker.exitcode==0 and data.read_bytes()==before,"shutdown or mutation")
        print("GetParameters "+json.dumps(dict(distro=lab.DIST,scope="closed_history",
              first=first,last=last,callbacks=3,clientResults=2,waitMs=50,
              timedOut="unknown",localCancelled=True,serverContinued=True,retry=False,
              snapshotUnchanged=True),separators=(",",":")),flush=True)
    finally:
        owner.close()
        if worker.is_alive():
            worker.terminate()
            worker.join(4)
        node.destroy_node()
        rclpy.shutdown()


if __name__=="__main__":
    main()
    from room_events import observe
    observe(compare_origin=True)

    # Inspect generated interface metadata in this isolated image only.
    from rosidl_runtime_py.get_interfaces import get_action_interfaces
    interfaces=get_action_interfaces()
    print("RoomActionTypes "+json.dumps(dict(distro=lab.DIST,
          actions=sorted(pkg+"/"+name for pkg,names in interfaces.items()
                         for name in names))),flush=True)
