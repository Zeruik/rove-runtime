# SPDX-License-Identifier: MIT
"""ROE1 experimental carrier. Only in the isolated, fixed room lab."""
from array import array
from io import BytesIO
import json
import multiprocessing as mp
from pathlib import Path
import queue
import struct
import tempfile
import threading
import time
from uuid import uuid4
import room_nodes as lab
from room_nodes import LEGACY,DIST,check,barrier
from room_overlap import Peer

TOPICS={1:"/room_shared/temp",2:"/room_shared/humidity",3:"/room_shared/roe1"}


def serialize(msg):
    if LEGACY:
        buffer=BytesIO()
        msg.serialize(buffer)
        return buffer.getvalue()
    from rclpy.serialization import serialize_message
    return serialize_message(msg)


def context(replay):
    rh,sid,pairs=lab.source()
    from tools.room_envelope import Archive
    root=rh.room.BASE/sid
    return rh,root,pairs,Archive((root/"archive.rn1").read_bytes(),sid,replay)


class Shared(Peer):
    def __init__(self,name,archive):
        super().__init__(name)
        from std_msgs.msg import UInt8MultiArray
        self.types[3]=UInt8MultiArray
        self.inbox=queue.Queue(4)
        self.archive=archive

    def advertise_all(self):
        for k,cls in self.types.items():
            self.pubs[k]=(self.node.Publisher(TOPICS[k],cls,queue_size=4,latch=False) if LEGACY
                          else self.node.create_publisher(cls,TOPICS[k],4))
        self.links(1)

    def withdraw(self):
        for pub in self.pubs.values():
            if LEGACY:
                pub.unregister()
            else:
                check(self.node.destroy_publisher(pub),"retire")
        self.pubs.clear()

    def subscribe_all(self):
        for k,cls in self.types.items():
            cb=self.callback(k)
            self.subs[k]=(self.node.Subscriber(TOPICS[k],cls,cb,queue_size=4) if LEGACY
                          else self.node.create_subscription(cls,TOPICS[k],cb,4))

    def publishers(self,count):
        deadline=time.monotonic()+12
        while any((s.get_num_connections() if LEGACY else self.node.count_publishers(TOPICS[k]))!=count
                  for k,s in self.subs.items()):
            check(time.monotonic()<deadline,"publisher count")
            self.step()

    def callback(self,k):
        def accept(msg):
            try:
                if k==3:
                    record=self.archive.decode(bytes(msg.data))
                    if (record.publisher,record.generation,record.kind,record.sequence)==(1,1,2,2):
                        self.entered.set()
                        check(self.release.wait(8),"cancellation")
                self.inbox.put_nowait((k,msg))
            except Exception:
                self.failed.set()
        return accept

    def transmit(self,k,message,blob):
        self.publish(k,message)
        carrier=self.types[3]()
        carrier.data=blob if LEGACY else array("B",blob)
        self.pubs[3].publish(carrier)

    def collect_four(self,rh,kind,expected,files):
        deadline=time.monotonic()+12
        while self.inbox.qsize()<4:
            check(not self.failed.is_set() and time.monotonic()<deadline,"missing callbacks")
            self.step()
        packets=[]
        headers=[]
        for _ in range(4):
            k,msg=self.inbox.get_nowait()
            check(type(msg) is self.types[k],"type")
            encoded=serialize(msg)
            files[int(k==3)].write(struct.pack(">I",len(encoded))+encoded)
            if k==3:
                check(not msg.layout.dim and msg.layout.data_offset==0,"layout")
                packets.append(bytes(msg.data))
                continue
            check(k==kind,"kind")
            h=msg.header
            if LEGACY:
                header=dict(seq=h.seq,stamp=dict(secs=h.stamp.secs,nsecs=h.stamp.nsecs),frame_id=h.frame_id)
            else:
                header=dict(stamp=dict(sec=h.stamp.sec,nanosec=h.stamp.nanosec),frame_id=h.frame_id)
            field="temperature" if k==1 else "relative_humidity"
            message={"header":header,field:getattr(msg,field),"variance":msg.variance}
            bare=rh.fields(DIST,*rh.route(DIST,k),message)
            reference=rh.fields(DIST,*rh.route(DIST,k),expected)
            headers.append(bare.pop("headerSeq"))
            reference.pop("headerSeq")
            check(bare==reference and bare["timely"] is None,"ordinary data")
        check(len(headers)==len(packets)==2,"coverage")
        return packets,headers


def publisher(number,replay,pipe):
    lab.isolation()
    _,_,pairs,archive=context(replay)
    node=Shared("p"+str(number),archive)
    generation=1
    try:
        node.advertise_all()
        pipe.send("ready")
        for i,(k,item) in enumerate(zip(lab.KINDS,pairs)):
            barrier(pipe,"offer")
            node.transmit(k,item["message"],archive.packet(number,generation,i))
            if number==1 and i==4:
                barrier(pipe,"retire")
                node.withdraw()
                pipe.send("gone")
                barrier(pipe,"new")
                generation=2
                node.advertise_all()
                pipe.send("ready")
        barrier(pipe,"retire")
        node.withdraw()
        pipe.send("gone")
    finally:
        node.close()
        pipe.close()


def exchange(node,pipes,rh,pairs,archive,files):
    from tools.room_envelope import Receiver,SIZE
    receiver=Receiver(archive)
    node.subscribe_all()
    for pipe in pipes:
        barrier(pipe,"ready")
    node.publishers(2)
    trace=[]
    for i,(kind,item) in enumerate(zip(lab.KINDS,pairs)):
        receiver.begin()
        if i==4:
            def cancel():
                if node.entered.wait(10):
                    receiver.cancel(1)
                    node.release.set()
            thread=threading.Thread(target=cancel)
            thread.start()
        for pipe in pipes:
            pipe.send("offer")
        blobs,seqs=node.collect_four(rh,kind,item["message"],files)
        if i==4:
            thread.join(10)
            check(node.release.is_set() and not thread.is_alive(),"callback not cancelled")
        if i==5:
            check(receiver.accept(stale)=="wrong_generation","stale admitted")
        records=[archive.decode(b) for b in blobs]
        check({r.publisher for r in records}=={1,2},"missing publisher")
        for blob in reversed(blobs):
            r=archive.decode(blob)
            state=receiver.accept(blob)
            if i==4 and r.publisher==1:
                stale=blob
                check(state=="cancelled_unknown","cancel lost")
            else:
                check(state=="history_match" and receiver.accept(blob)=="duplicate","duplicate")
        trace.append(dict(kind=kind,seq=item["key"]["seq"],plainHeaderSeq=seqs,
                          packetOrder=[r.publisher for r in records],outcomes=receiver.finish()))
        if i==4:
            pipes[0].send("retire")
            barrier(pipes[0],"gone")
            node.publishers(1)
            receiver.reconnect(1)
            pipes[0].send("new")
            barrier(pipes[0],"ready")
            node.publishers(2)
    for pipe in pipes:
        pipe.send("retire")
    for pipe in pipes:
        barrier(pipe,"gone")
    node.publishers(0)
    check(not node.failed.is_set() and node.inbox.empty(),"extra or failed callback")
    stored=[f.tell() for f in files]
    return dict(profile=DIST,trace=trace,stored=stored,serialized=[n-18*4 for n in stored],
                packetBytes=18*SIZE,ordinaryUnattributed=18,historyMatches=17,
                cancelledUnknown=1,processing="unknown",retry=False,publisherCounts=[2,1,2,0])


def main():
    lab.isolation()
    Path("/tmp/log").mkdir(exist_ok=True)
    replay=uuid4().hex
    rh,folder,pairs,archive=context(replay)
    def snapshot():
        return {p:p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    original=snapshot()
    report=rh.inspect(DIST,folder.name)
    master=None
    if LEGACY:
        from rosmaster.master import Master
        master=Master(11311)
        master.start()
    ctx=mp.get_context("spawn")
    pipes=[]
    workers=[]
    node=None
    try:
        for n in (1,2):
            owner,peer=ctx.Pipe()
            pipes.append(owner)
            proc=ctx.Process(target=publisher,args=(n,replay,peer))
            proc.start()
            workers.append(proc)
            peer.close()
        node=Shared("shared",archive)
        with tempfile.TemporaryFile(dir="/tmp") as plain,tempfile.TemporaryFile(dir="/tmp") as carrier:
            result=exchange(node,pipes,rh,pairs,archive,(plain,carrier))
            for f,size in zip((plain,carrier),result["stored"]):
                f.flush()
                f.seek(0)
                check(len(f.read())==size,"short log")
        for proc in workers:
            proc.join(10)
            check(proc.exitcode==0,"publisher failed")
        check(snapshot()==original and len(original)==8 and rh.inspect(DIST,folder.name)==report,"source change")
        result.update(sourceBytes=sum(map(len,original.values())),archive=rh.PIN,
                      sourceExpired=sum(r["local"]["sourceExpired"] for r in report["rows"]))
        print("ROE1 "+json.dumps(result,separators=(",",":")),flush=True)
    finally:
        for pipe in pipes:
            pipe.close()
        for proc in workers:
            if proc.is_alive():
                proc.terminate()
                proc.join(4)
        if node:
            node.close()
        if master:
            master.stop()
