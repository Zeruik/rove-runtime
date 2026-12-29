# SPDX-License-Identifier: MIT
"""Three processes. Two bounded historical replay publishers, one receiving node."""
import json
import multiprocessing as mp
from pathlib import Path
import queue
import sys
import threading
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
import room_nodes as lab
from room_nodes import LEGACY,DIST,check,barrier


def topic(lane):
    name,epoch,kind=lane
    return "/room_history/"+name+"/g"+str(epoch)+("/temp" if kind==1 else "/humidity")


class Peer(lab.Endpoint):
    def __init__(self,name):
        from sensor_msgs.msg import Temperature,RelativeHumidity
        self.types={1:Temperature,2:RelativeHumidity}
        self.pubs={}
        self.subs={}
        self.inbox=queue.Queue(2)
        self.failed=threading.Event()
        self.entered=threading.Event()
        self.release=threading.Event()
        self.seen=0
        if LEGACY:
            import rospy
            rospy.init_node("history_"+name,disable_rosout=True,disable_signals=True)
            self.node=rospy
        else:
            import rclpy
            rclpy.init(args=[])
            self.node=rclpy.create_node("history_"+name,enable_rosout=False,start_parameter_services=False)

    def advertise(self,name,epoch):
        for k,cls in self.types.items():
            route=topic((name,epoch,k))
            self.pubs[k]=(self.node.Publisher(route,cls,queue_size=4,latch=False) if LEGACY
                          else self.node.create_publisher(cls,route,4))

    def retire(self):
        self.links(0)
        for pub in self.pubs.values():
            if LEGACY:
                pub.unregister()
            else:
                check(self.node.destroy_publisher(pub),"publisher retirement")
        self.pubs.clear()

    def watch(self,name,epoch):
        for k,cls in self.types.items():
            lane=(name,epoch,k)
            cb=self.listener(lane)
            self.subs[lane]=(self.node.Subscriber(topic(lane),cls,cb,queue_size=4) if LEGACY
                             else self.node.create_subscription(cls,topic(lane),cb,4))

    def unwatch(self,name):
        for lane in tuple(self.subs):
            if lane[0]==name:
                sub=self.subs.pop(lane)
                if LEGACY:
                    sub.unregister()
                else:
                    check(self.node.destroy_subscription(sub),"subscription retirement")

    def listener(self,lane):
        def callback(msg):
            if lane==("a",1,2):
                self.seen+=1
                if self.seen==2:
                    self.entered.set()
                    if not self.release.wait(8):
                        self.failed.set()
                        return
            try:
                self.inbox.put_nowait((lane,msg))
            except queue.Full:
                self.failed.set()
        return callback

    def collect(self,kind,rh):
        stop=time.monotonic()+12
        while self.inbox.qsize()<2:
            check(not self.failed.is_set() and time.monotonic()<stop,"pair deadline or overflow")
            self.step()
        rows={}
        for _ in range(2):
            lane,msg=self.inbox.get_nowait()
            check(lane not in rows and lane[2]==kind and type(msg) is self.types[kind],"duplicate or type")
            h=msg.header
            if LEGACY:
                header=dict(seq=h.seq,frame_id=h.frame_id,stamp=dict(secs=h.stamp.secs,nsecs=h.stamp.nsecs))
            else:
                header=dict(frame_id=h.frame_id,stamp=dict(sec=h.stamp.sec,nanosec=h.stamp.nanosec))
            field="temperature" if kind==1 else "relative_humidity"
            data={"header":header,field:getattr(msg,field),"variance":msg.variance}
            bare=rh.fields(DIST,*rh.route(DIST,kind),data)
            check(bare["timely"] is None and bare["visibleNs"] is None,"clock inference")
            rows[lane]=data
        return rows


def publisher(name,pipe):
    lab.isolation()
    _,_,pairs=lab.source()
    from tools.room_identity import source_key
    node=Peer(name)
    epoch=1
    try:
        node.advertise(name,epoch)
        node.links(1)
        pipe.send("ready")
        for i,(kind,item) in enumerate(zip(lab.KINDS,pairs)):
            barrier(pipe,"offer")
            key=source_key((name,epoch,kind),item)
            node.publish(kind,item["message"])
            pipe.send_bytes(key)
            if i==4 and name=="a":
                barrier(pipe,"retire")
                node.retire()
                pipe.send("gone")
                barrier(pipe,"new")
                epoch=2
                node.advertise(name,epoch)
                node.links(1)
                pipe.send("ready")
        barrier(pipe,"retire")
        node.retire()
        pipe.send("gone")
    finally:
        node.close()
        pipe.close()


def replay(node,pipes,rh,pairs):
    from tools.room_identity import Window
    for name in pipes:
        node.watch(name,1)
    for pipe in pipes.values():
        barrier(pipe,"ready")
    outcomes=[]
    stale=None
    trace=[]
    side_bytes=0
    for i,(kind,item) in enumerate(zip(lab.KINDS,pairs)):
        epoch=1 if i<=4 else 2
        a,b=("a",epoch,kind),("b",1,kind)
        window=Window(epoch,item,kind)
        if i==4:
            def cancel():
                if node.entered.wait(10) and window.cancel(a):
                    node.release.set()
            retire=threading.Thread(target=cancel)
            retire.start()
        for pipe in pipes.values():
            pipe.send("offer")
        keys={}
        for name,pipe in pipes.items():
            check(pipe.poll(10),"source report absent")
            keys[name]=pipe.recv_bytes(1024)
            side_bytes+=len(keys[name])
        rows=node.collect(kind,rh)
        check(set(rows)=={a,b} and all(window.bare(kind,r)=="ambiguous" for r in rows.values()),"fields")
        if i==4:
            retire.join(10)
            check(not retire.is_alive() and node.release.is_set(),"cancel barrier")
            stale=(a,keys["a"],kind,rows[a])
        if i==7:
            check(window.resolve(*stale)=="wrong_lane_or_epoch","old generation admitted")
        check(window.resolve(a,keys["b"],kind,rows[a])==
              ("cancelled_unknown" if i==4 else "missing_or_wrong_key"),"swapped evidence")
        for lane in (b,a):
            outcome=window.resolve(lane,keys[lane[0]],kind,rows[lane])
            want="cancelled_unknown" if i==4 and lane==a else "history_match"
            check(outcome==want,"incorrect association")
            outcomes.append(outcome)
            if want=="history_match":
                check(window.resolve(lane,keys[lane[0]],kind,rows[lane])=="duplicate","duplicate admitted")
        window.finish()
        trace.append(dict(kind=kind,seq=item["key"]["seq"],firstQueued=next(iter(rows))[0],
                          epochA=epoch,headerSeq=[rows[x]["header"].get("seq") for x in (a,b)],
                          resultA=outcomes[-1],resultB=outcomes[-2]))
        if i==4:
            node.unwatch("a")
            pipes["a"].send("retire")
            barrier(pipes["a"],"gone")
            node.watch("a",2)
            pipes["a"].send("new")
            barrier(pipes["a"],"ready")
    for name,pipe in pipes.items():
        node.unwatch(name)
        pipe.send("retire")
    for pipe in pipes.values():
        barrier(pipe,"gone")
    check(not node.failed.is_set() and node.inbox.empty() and len(outcomes)==18,"unexpected callback")
    return dict(profile=DIST,trace=trace,rawAmbiguous=len(outcomes),associated=outcomes.count("history_match"),
                cancelledUnknown=outcomes.count("cancelled_unknown"),sideKeyBytes=side_bytes,
                staleRejected=True,reconnected=True,processing="unknown",retry=False)


def main():
    lab.isolation()
    Path("/tmp/log").mkdir(exist_ok=True)
    rh,sid,pairs=lab.source()
    folder=rh.room.BASE/sid
    def snapshot():
        return {p:p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    before=snapshot()
    report=rh.inspect(DIST,sid)
    master=None
    if LEGACY:
        from rosmaster.master import Master
        master=Master(11311)
        master.start()
    ctx=mp.get_context("spawn")
    workers=[]
    pipes={}
    node=None
    try:
        for name in ("a","b"):
            pipes[name],peer=ctx.Pipe()
            worker=ctx.Process(target=publisher,args=(name,peer))
            worker.start()
            workers.append(worker)
            peer.close()
        node=Peer("sink")
        result=replay(node,pipes,rh,pairs)
        for worker in workers:
            worker.join(10)
            check(worker.exitcode==0,"publisher exit")
        check(snapshot()==before and len(before)==8 and report==rh.inspect(DIST,sid),"source changed")
        expired=sum(r["local"]["sourceExpired"] for r in report["rows"])
        check(expired==1 and result["associated"]==17 and result["cancelledUnknown"]==1,"counts")
        result.update(localExpired=expired,filesUnchanged=len(before),archive=rh.PIN)
        print("RNX2 "+json.dumps(result,separators=(",",":")),flush=True)
    finally:
        for pipe in pipes.values():
            pipe.close()
        for worker in workers:
            if worker.is_alive():
                worker.terminate()
                worker.join(4)
        if node:
            node.close()
        if master:
            master.stop()
