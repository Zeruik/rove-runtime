# SPDX-License-Identifier: MIT
"""Native ROS 2 atomic settings for a disposable historical row filter only."""
from hashlib import sha256
import json
import multiprocessing as mp
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from room_parameters import guard,lab,check
from tools.rove_node import history

NODE="rove_lab_view"
KEYS=("view.max_age_ms","view.take_every")
START=[8,1]
INVALID=[1,0]
VALID=[9,2]
HELD=[1,1]


def eligible(values):
    return (len(values)==2 and all(type(v) is int for v in values)
            and 1<=values[0]<=9 and 1<=values[1]<=6)


def counts(raw,values):
    check(eligible(values),"filter bounds")
    rows=list(history(raw.splitlines(True)))
    check([r["kind"] for r in rows]==[1,2]*6,"room pairs")
    age,stride=values
    return [sum(r["kind"]==k and (r["seq"]-1)%stride==0
                and r["visible"]-r["capture"]<age*1000000 for r in rows) for k in (1,2)]


def server(pipe):
    guard()
    import rclpy
    from rcl_interfaces.msg import SetParametersResult
    rclpy.init(args=[])
    node=rclpy.create_node(NODE,enable_rosout=False)
    for key,value in zip(KEYS,START):
        node.declare_parameter(key,value,ignore_override=True)
    attempts=[]
    raw=(ROOT/"filter.rn1").read_bytes()

    def validate(parameters):
        values=[p.value for p in parameters]
        check([p.name for p in parameters]==list(KEYS),"fields")
        attempts.append(values)
        if values==HELD:
            pipe.send("validating")
            lab.barrier(pipe,"continue")
        if not eligible(values):
            return SetParametersResult(successful=False,reason="view_bounds")
        return SetParametersResult(successful=True)

    node.add_on_set_parameters_callback(validate)
    try:
        deadline=time.monotonic()+35
        while True:
            check(time.monotonic()<deadline,"server deadline")
            rclpy.spin_once(node,timeout_sec=.025)
            if pipe.poll():
                word=pipe.recv()
                if word=="finish":
                    break
                check(word=="sample","sample barrier")
                values=[node.get_parameter(k).value for k in KEYS]
                pipe.send((values,counts(raw,values)))
        check(attempts==[INVALID,VALID,HELD],"unexpected request count")
        pipe.send(attempts)
    finally:
        node.destroy_node()
        rclpy.shutdown()
        pipe.close()


def main():
    guard()
    import rclpy
    from rcl_interfaces.srv import SetParametersAtomically,GetParameters
    from rcl_interfaces.msg import Parameter,ParameterValue,ParameterEvent
    from rclpy.qos import qos_profile_parameter_events
    path=ROOT/"filter.rn1"
    raw=path.read_bytes()
    ctx=mp.get_context("spawn")
    owner,peer=ctx.Pipe()
    worker=ctx.Process(target=server,args=(peer,))
    worker.start()
    peer.close()
    rclpy.init(args=[])
    node=rclpy.create_node("rove_lab_observer",enable_rosout=False,start_parameter_services=False)
    events=[]
    snapshots=[]
    def observe(msg):
        if msg.node!="/"+NODE or not msg.changed_parameters:
            return
        check(not msg.deleted_parameters and not msg.new_parameters,"change only")
        fields=msg.changed_parameters
        check(len(fields)==2 and all(x.value.type==2 for x in fields),"typed pair")
        by_name={x.name:x.value.integer_value for x in fields}
        events.append([by_name[k] for k in KEYS])

    def wait(predicate):
        until=time.monotonic()+6
        while not predicate():
            check(worker.is_alive() and time.monotonic()<until,"unknown, no retry")
            rclpy.spin_once(node,timeout_sec=.05)

    def update(pair):
        request=SetParametersAtomically.Request()
        request.parameters=[Parameter(name=k,value=ParameterValue(type=2,integer_value=v))
                            for k,v in zip(KEYS,pair)]
        return setter.call_async(request)

    def snapshot(pair,expected):
        result=getter.call_async(GetParameters.Request(names=list(KEYS)))
        wait(result.done)
        check([(x.type,x.integer_value) for x in result.result().values]==[(2,v) for v in pair],"readback")
        owner.send("sample")
        check(owner.poll(5) and owner.recv()==(pair,expected),"applied filter")
        snapshots.append([pair,expected])

    try:
        sub=node.create_subscription(ParameterEvent,"/parameter_events",observe,qos_profile_parameter_events)
        getter=node.create_client(GetParameters,"/"+NODE+"/get_parameters")
        setter=node.create_client(SetParametersAtomically,"/"+NODE+"/set_parameters_atomically")
        check(getter.wait_for_service(timeout_sec=10) and setter.wait_for_service(timeout_sec=5),"services")
        # Both the observer and the disposable node have parameter event publishers.
        wait(lambda: node.count_publishers("/parameter_events")>=2)
        snapshot(START,[5,5])
        first=update(INVALID)
        wait(first.done)
        refusal=first.result().result
        check(not refusal.successful and refusal.reason=="view_bounds","atomic refusal")
        snapshot(START,[5,5])
        second=update(VALID)
        wait(second.done)
        check(second.result().result.successful,"accepted")
        wait(lambda: len(events)>=1)
        snapshot(VALID,[3,3])
        held=update(HELD)
        lab.barrier(owner,"validating")
        rclpy.spin_until_future_complete(node,held,timeout_sec=.05)
        check(not held.done(),"premature reply")
        setter.remove_pending_request(held)
        held.cancel()
        owner.send("continue")
        wait(lambda: len(events)>=2)
        snapshot(HELD,[0,0])
        owner.send("finish")
        check(owner.poll(5) and owner.recv()==[INVALID,VALID,HELD],"attempts")
        worker.join(5)
        check(worker.exitcode==0 and held.cancelled() and events==[VALID,HELD],"completion")
        check(raw==path.read_bytes(),"changed archive")
        print("RoomAtomic "+json.dumps(dict(distro=lab.DIST,archive=sha256(raw).hexdigest(),
              attempts=[INVALID,VALID,HELD],replies=["rejected","accepted","unknown"],
              reason=refusal.reason,events=events,readbackAndCounts=snapshots,
              waitBudgetMs=50,localCancelled=True,retry=False,unchanged=True),separators=(",",":")),flush=True)
    finally:
        owner.close()
        if worker.is_alive():
            worker.terminate()
            worker.join(4)
        node.destroy_node()
        rclpy.shutdown()


if __name__=="__main__":
    main()
