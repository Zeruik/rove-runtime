# SPDX-License-Identifier: MIT
"""Only two fixed observation topics in a disconnected, read-only ROS lab."""
import json
import multiprocessing as mp
import os
from pathlib import Path
import queue
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
DIST=os.environ.get("ROS_DISTRO")
LEGACY=DIST=="noetic"
KINDS=(1,2,1,1,2,1,1,2,1)


def check(ok,reason):
    if not ok:
        raise RuntimeError(reason)


def isolation():
    env=os.environ
    check(sys.platform=="linux" and ROOT==Path("/lab") and DIST in ("noetic","humble","jazzy")
          and os.geteuid()==65534 and set(os.listdir("/sys/class/net"))=={"lo"}
          and all(os.statvfs(p).f_flag & os.ST_RDONLY for p in ("/",ROOT))
          and env.get("ROS_LOG_DIR")=="/tmp/log","isolated lab required")
    if LEGACY:
        check(env.get("ROS_MASTER_URI")=="http://127.0.0.1:11311" and
              env.get("ROS_IP")=="127.0.0.1" and not env.get("ROS_HOSTNAME"),"master")
    else:
        check(env.get("ROS_DOMAIN_ID")=="47" and env.get("RMW_IMPLEMENTATION")=="rmw_fastrtps_cpp"
              and (env.get("ROS_LOCALHOST_ONLY")=="1" if DIST=="humble"
                   else env.get("ROS_AUTOMATIC_DISCOVERY_RANGE")=="LOCALHOST"),"domain")


def source():
    sys.path.insert(0,str(ROOT))
    from examples import room_ros_history as rh
    folder,=rh.room.BASE.iterdir()
    raw=(folder/"archive.rn1").read_bytes()
    return rh,folder.name,rh.project(DIST,folder.name,raw)


class Endpoint:
    def __init__(self,echo):
        from sensor_msgs.msg import Temperature,RelativeHumidity
        self.types={1:Temperature,2:RelativeHumidity}
        self.inbox=queue.Queue(24)
        self.overflow=False
        self.pubs={}
        self.subs={}
        name="room_echo" if echo else "room_source"
        if LEGACY:
            import rospy
            rospy.init_node(name,disable_rosout=True,disable_signals=True)
            self.node=rospy
        else:
            import rclpy
            rclpy.init(args=[])
            self.node=rclpy.create_node(name,enable_rosout=False,start_parameter_services=False)
        for k,cls in self.types.items():
            suffix="temp" if k==1 else "humidity"
            tx="/room_history/"+("back/" if echo else "out/")+suffix
            rx="/room_history/"+("out/" if echo else "back/")+suffix
            cb=self.callback(k)
            if LEGACY:
                self.pubs[k]=rospy.Publisher(tx,cls,queue_size=4,latch=False)
                self.subs[k]=rospy.Subscriber(rx,cls,cb,queue_size=4)
            else:
                self.pubs[k]=self.node.create_publisher(cls,tx,4)
                self.subs[k]=self.node.create_subscription(cls,rx,cb,4)

    def callback(self,k):
        def accept(msg):
            try:
                self.inbox.put_nowait((k,msg))
            except queue.Full:
                self.overflow=True
        return accept

    def step(self):
        if LEGACY:
            time.sleep(.01)
        else:
            import rclpy
            rclpy.spin_once(self.node,timeout_sec=.02)

    def links(self,n):
        deadline=time.monotonic()+12
        while any((p.get_num_connections() if LEGACY else p.get_subscription_count())!=n
                  for p in self.pubs.values()):
            check(time.monotonic()<deadline,"discovery or disconnect timeout")
            self.step()

    def publish(self,k,data):
        msg=self.types[k]()
        header=data["header"]
        msg.header.frame_id=header["frame_id"]
        if LEGACY:
            # Force a different application value. Observe the real publisher's sequence.
            msg.header.seq=9000+header["seq"]
        for key,value in header["stamp"].items():
            setattr(msg.header.stamp,key,value)
        field="temperature" if k==1 else "relative_humidity"
        setattr(msg,field,data[field])
        msg.variance=data["variance"]
        self.pubs[k].publish(msg)

    def receive(self,k,expected):
        deadline=time.monotonic()+8
        while self.inbox.empty():
            check(time.monotonic()<deadline,"missing callback")
            self.step()
        kind,msg=self.inbox.get_nowait()
        check(not self.overflow and kind==k and type(msg) is self.types[k],"unexpected callback")
        h=msg.header
        if LEGACY:
            header=dict(seq=h.seq,stamp=dict(secs=h.stamp.secs,nsecs=h.stamp.nsecs),frame_id=h.frame_id)
        else:
            header=dict(stamp=dict(sec=h.stamp.sec,nanosec=h.stamp.nanosec),frame_id=h.frame_id)
        field="temperature" if k==1 else "relative_humidity"
        result={"header":header,field:getattr(msg,field),"variance":msg.variance}
        check(result==expected,"wire fields differ")
        return result

    def cancel(self):
        for sub in self.subs.values():
            if LEGACY:
                sub.unregister()
            else:
                check(self.node.destroy_subscription(sub),"unsubscribe failed")
        self.links(0)
        check(not self.overflow and self.inbox.empty(),"extra callback")

    def close(self):
        if LEGACY:
            self.node.signal_shutdown("fixture complete")
        else:
            import rclpy
            self.node.destroy_node()
            rclpy.shutdown()


def barrier(pipe,word):
    check(pipe.poll(15) and pipe.recv()==word,"peer "+word)


def echo(pipe):
    isolation()
    _,_,pairs=source()
    node=Endpoint(True)
    try:
        node.links(1)
        pipe.send("ready")
        for k,item in zip(KINDS,pairs):
            data=node.receive(k,item["message"])
            node.publish(k,data)
        barrier(pipe,"cancel")
        node.cancel()
        pipe.send("closed")
        barrier(pipe,"finish")
    finally:
        node.close()
        pipe.close()


def main():
    isolation()
    Path("/tmp/log").mkdir(exist_ok=True)
    rh,sid,pairs=source()
    root=rh.room.BASE/sid
    def snapshot():
        return {p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
    original=snapshot()
    report=rh.inspect(DIST,sid)
    check(len(pairs)==len(KINDS)==len(report["rows"]),"fixture")
    master=None
    if LEGACY:
        from rosmaster.master import Master
        master=Master(11311)
        master.start()
    ctx=mp.get_context("spawn")
    owner,peer=ctx.Pipe()
    worker=ctx.Process(target=echo,args=(peer,))
    worker.start()
    peer.close()
    node=None
    try:
        node=Endpoint(False)
        node.links(1)
        barrier(owner,"ready")
        returned=[]
        for k,item in zip(KINDS,pairs):
            node.publish(k,item["message"])
            data=node.receive(k,item["message"])
            key=item["key"]
            decoded=rh.fields(DIST,key["topic"],key["type"],data)
            check(decoded["visibleNs"] is None and decoded["timely"] is None,"invented time")
            returned.append(dict(key=key,message=data))
        owner.send("cancel")
        node.cancel()
        barrier(owner,"closed")
        owner.send("finish")
        worker.join(10)
        check(worker.exitcode==0,"peer not closed")
        check(rh.inspect(DIST,sid,batch=returned)==report and snapshot()==original,"receipt mismatch")
        temp=[x["local"] for x in report["rows"] if x["fieldsOnly"]["kind"]==1]
        humidity=[x["local"]["readers"]["humidity"] for x in report["rows"] if x["fieldsOnly"]["kind"]==2]
        check(sum(x["sourceExpired"] for x in temp)==1 and temp[3]["sourceExpired"]
              and temp[1]["readers"]["ordinary"]["processing"]=="unknown"
              and all(x["readers"]["lagging"]["delivery"]=="gap" for x in temp)
              and humidity[-1]["terminal"]=="revoked" and humidity[-1]["delivery"]=="unknown","local facts")
        print("RNX1 "+json.dumps(dict(distro=DIST,archive=rh.PIN,shaFilesUnchanged=len(original),
            forward=[6,3],returned=[6,3],unknownVisibility=9,expiredLocal=1,
            humidityLast="unknown",laggingGaps=6,disconnected=True,
            headerSequence="publisher_rewritten" if LEGACY else "absent",
            correlation="retained_order_single_outstanding",retry=False),sort_keys=True),flush=True)
    finally:
        owner.close()
        if worker.is_alive():
            worker.terminate()
            worker.join(4)
        if node:
            node.close()
        if master:
            master.stop()


if __name__=="__main__":
    main()
