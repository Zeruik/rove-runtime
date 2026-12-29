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
from room_binding import identities,project
from room_read_cut import Trial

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


def tickets():
    return identities([(ROOT/name).read_bytes() for name in ("first.seal","second.seal")],
                      (ROOT/"events.origin").read_bytes(),(ROOT/"events.ref").read_bytes(),PIN)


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
            self.bound=None
            self.generation=0
            self.trial=Trial()

        def on_configure(self,state):
            self.bound=tickets()[self.generation]
            self.generation+=1
            self.records=load(path.read_bytes())
            self.trace.append("configure")
            return TransitionCallbackReturn.SUCCESS

        def on_activate(self,state):
            check(self.records is not None,"no history")
            self.trial.gate.activate(self.bound,self.records)
            self.readable=True
            self.trace.append("activate")
            return TransitionCallbackReturn.SUCCESS

        def on_deactivate(self,state):
            self.trial.gate.deactivate()
            self.readable=False
            self.trace.append("deactivate")
            return TransitionCallbackReturn.SUCCESS

        def on_cleanup(self,state):
            self.readable=False
            self.records=None
            self.bound=None
            self.trace.append("cleanup")
            return TransitionCallbackReturn.SUCCESS

        def on_shutdown(self,state):
            self.readable=False
            self.records=None
            self.bound=None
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
                    pipe.send((node.trace,node.trial.report,node.trial.operations,node.trial.cancel_orders))
                    break
                if query=="begin_cut":
                    check(node.readable,"inactive")
                    node.trial.begin(node.bound,node.records)
                    pipe.send("held")
                    continue
                if query=="end_cut":
                    check(not node.readable,"active")
                    pipe.send(node.trial.finish())
                    continue
                op,state,ticket=query
                check(op=="sample","test query")
                status,rows=project(node.bound,node.records,node.readable,state,ticket)
                pipe.send((node.records is not None,status,rows))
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
    probes=[]
    cuts=[]
    generations=tickets()
    from room_read_model import verify
    verify(generations,expected,lab.DIST)
    generation=0

    def probe(name,state,ticket,want):
        owner.send(("sample",state,ticket))
        check(owner.poll(4),"unknown data availability")
        loaded,status,rows=owner.recv()
        check(status==want and rows==(expected if want=="history" else None),name)
        probes.append([len(results),generation,name,state,status,0 if rows is None else len(rows)])
        return loaded,rows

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
            check((state.id,state.label)==(states[want],want),"state readback")
            if label=="configure" and response:
                generation+=1
            token=generations[max(0,generation-1)]
            loaded,rows=probe("selected",state.label,token,
                              "history" if want=="active" else "unavailable")
            if label=="activate" and response:
                probe("missing_state",None,token,"unknown")
                probe("missing_ticket",state.label,None,"unknown")
                probe("wrong_revision",state.label,token[:3]+(11,)+token[4:],"mismatch")
                probe("wrong_schema",state.label,("RPJ2",)+token[1:],"mismatch")
                probe("other_session",state.label,generations[2-generation],"mismatch")
                owner.send("begin_cut")
                check(owner.poll(7) and owner.recv()=="held","read start unknown")
            if label=="deactivate":
                owner.send("end_cut")
                check(owner.poll(5),"read end unknown")
                cuts.append(owner.recv())
                probe("cached_active","active",token,"unavailable")
            record=[label,response,state.id,state.label,loaded,len(rows) if rows is not None else None]
            results.append(record)
            check(response==accepted and (state.id,state.label)==(states[want],want),str(record))
            check(loaded==(want in ("inactive","active")),"cache lifecycle")
            check(rows==(expected if want=="active" else None),"availability")
        owner.send("finish")
        check(owner.poll(4),"unknown callbacks")
        callbacks,late,operations,orders=owner.recv()
        check(callbacks==[label for label,ok,_ in PLAN if ok],"callback trace")
        worker.join(5)
        check(worker.exitcode==0 and raw==path.read_bytes(),"exit or archive")
        check(generation==2 and generations==tickets(),"session continuity")
        check(len(cuts)==2,"cut count")
        check(len(late)==2,"late schedules")
        print("RoomCancel "+json.dumps(dict(distro=lab.DIST,archive=PIN,reader="B",epoch=2,
              orders=orders),separators=(",",":")),flush=True)
        print("RoomOperations "+json.dumps(dict(distro=lab.DIST,archive=PIN,**operations),
              separators=(",",":")),flush=True)
        print("RoomLateAck "+json.dumps(dict(distro=lab.DIST,archive=PIN,orders=late,
              final=cuts[-1]["receipts"],current=False,retry=False),separators=(",",":")),flush=True)
        print("RoomReadCut "+json.dumps(dict(distro=lab.DIST,archive=PIN,rounds=cuts,
              current=False,originalProcessing="unknown"),separators=(",",":")),flush=True)
        print("RoomBinding "+json.dumps(dict(distro=lab.DIST,archive=PIN,trace=probes,
              schema="RPJ1",revision=12,head=2,sourceState="closed",current=False,
              processing="unknown",retry=False),separators=(",",":")),flush=True)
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
