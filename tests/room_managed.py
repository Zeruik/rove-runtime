# SPDX-License-Identifier: MIT
"""Managed lifecycle for a fixed synthetic archive. Only inside the isolated room lab."""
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

NAME="rove_lab_history_reader"
PIN="1eb7612f074e9ea90b638ce948f6ac80ceef2df8aaaea386f82a13d69e383c5d"
# Request label, expected response, independently queried primary state.
PLAN=((None,None,"unconfigured"),("activate",False,"unconfigured"),
      ("configure",True,"inactive"),("configure",False,"inactive"),
      ("activate",True,"active"),("cleanup",False,"active"),
      ("deactivate",True,"inactive"),("cleanup",True,"unconfigured"),
      ("activate",False,"unconfigured"),("configure",True,"inactive"),
      ("activate",True,"active"),("deactivate",True,"inactive"),
      ("cleanup",True,"unconfigured"),("shutdown",True,"finalized"))


def load(raw):
    check(sha256(raw).hexdigest()==PIN,"archive identity")
    rows=list(history(raw.splitlines(True)))
    check([r["kind"] for r in rows]==[1,2]*6,"paired records")
    return [(r["kind"],r["seq"],r["value"]) for r in rows]


def serve(pipe):
    guard()
    import rclpy
    from rclpy.lifecycle import LifecycleNode,TransitionCallbackReturn
    path=ROOT/"filter.rn1"

    class Reader(LifecycleNode):
        def __init__(self):
            super().__init__(NAME,enable_rosout=False,start_parameter_services=False)
            self.records=None
            self.readable=False
            self.trace=[]

        def on_configure(self,state):
            self.records=load(path.read_bytes())
            self.trace.append("configure")
            return TransitionCallbackReturn.SUCCESS

        def on_activate(self,state):
            check(self.records is not None,"no history")
            self.readable=True
            self.trace.append("activate")
            return TransitionCallbackReturn.SUCCESS

        def on_deactivate(self,state):
            self.readable=False
            self.trace.append("deactivate")
            return TransitionCallbackReturn.SUCCESS

        def on_cleanup(self,state):
            self.readable=False
            self.records=None
            self.trace.append("cleanup")
            return TransitionCallbackReturn.SUCCESS

        def on_shutdown(self,state):
            self.readable=False
            self.records=None
            self.trace.append("shutdown")
            return TransitionCallbackReturn.SUCCESS

    rclpy.init(args=[])
    node=Reader()
    try:
        until=time.monotonic()+32
        while True:
            check(time.monotonic()<until,"reader deadline")
            rclpy.spin_once(node,timeout_sec=.02)
            if pipe.poll():
                query=pipe.recv()
                if query=="finish":
                    pipe.send(node.trace)
                    break
                check(query=="sample","test query")
                pipe.send((node.records is not None,node.records if node.readable else None))
    finally:
        node.destroy_node()
        rclpy.shutdown()
        pipe.close()


def main():
    guard()
    try:
        import rclpy
        from rclpy.lifecycle import LifecycleNode,TransitionCallbackReturn
        from lifecycle_msgs.msg import Transition,State
        from lifecycle_msgs.srv import ChangeState,GetState
        from rclpy.type_support import check_for_type_support
        for item in (Transition,State,ChangeState,GetState):
            check_for_type_support(item)
    except ImportError as exc:
        print("RoomLifecycle unavailable",lab.DIST,type(exc).__name__,flush=True)
        raise
    print("LifecycleTypes",lab.DIST,"LifecycleNode GetState ChangeState State Transition",flush=True)
    states=dict(unconfigured=State.PRIMARY_STATE_UNCONFIGURED,inactive=State.PRIMARY_STATE_INACTIVE,
                active=State.PRIMARY_STATE_ACTIVE,finalized=State.PRIMARY_STATE_FINALIZED)
    path=ROOT/"filter.rn1"
    raw=path.read_bytes()
    expected=load(raw)
    ctx=mp.get_context("spawn")
    owner,peer=ctx.Pipe()
    worker=ctx.Process(target=serve,args=(peer,))
    worker.start()
    peer.close()
    rclpy.init(args=[])
    client=rclpy.create_node("rove_lab_lifecycle_reader",enable_rosout=False,start_parameter_services=False)
    results=[]

    def request(service,message):
        future=service.call_async(message)
        rclpy.spin_until_future_complete(client,future,timeout_sec=4)
        check(future.done() and not future.cancelled(),"unknown response, no retry")
        return future.result()

    try:
        read=client.create_client(GetState,"/"+NAME+"/get_state")
        change=client.create_client(ChangeState,"/"+NAME+"/change_state")
        check(read.wait_for_service(timeout_sec=10) and change.wait_for_service(timeout_sec=5),"services")
        for label,accepted,want in PLAN:
            response=None
            if label:
                req=ChangeState.Request(transition=Transition(label=label))
                response=request(change,req).success
            state=request(read,GetState.Request()).current_state
            owner.send("sample")
            check(owner.poll(4),"unknown data availability")
            loaded,rows=owner.recv()
            record=[label,response,state.id,state.label,loaded,len(rows) if rows is not None else None]
            results.append(record)
            check(response==accepted and (state.id,state.label)==(states[want],want),str(record))
            check(loaded==(want in ("inactive","active")),"cache lifecycle")
            check(rows==(expected if want=="active" else None),"availability")
        owner.send("finish")
        check(owner.poll(4),"unknown callbacks")
        callbacks=owner.recv()
        check(callbacks==[label for label,ok,_ in PLAN if ok],"callback trace")
        worker.join(5)
        check(worker.exitcode==0 and raw==path.read_bytes(),"exit or archive")
        print("RoomLifecycle "+json.dumps(dict(distro=lab.DIST,archive=PIN,trace=results,
              callbacks=callbacks,unchanged=True,retry=False,processing="unknown"),
              separators=(",",":")),flush=True)
    finally:
        owner.close()
        if worker.is_alive():
            worker.terminate()
            worker.join(4)
        client.destroy_node()
        rclpy.shutdown()


if __name__=="__main__":
    main()
