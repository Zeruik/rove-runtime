# SPDX-License-Identifier: MIT
"""Two trusted local RN1 publishers with one shared queue and no identity side channel."""
import json
import multiprocessing as mp
from pathlib import Path
import struct
import sys
import tempfile
from uuid import uuid4
from zlib import crc32

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.room_envelope import Archive,Receiver,SIZE
from tools.mcp_bundle import fixture


def child(publisher,session,replay,grants,output):
    archive=Archive(fixture(True),session,replay)
    for i,line in enumerate(archive.lines):
        assert grants.poll(10) and grants.recv()==i
        generation=2 if publisher==1 and i>=5 else 1
        output.put(("ordinary",line),timeout=5)
        output.put(("packet",archive.packet(publisher,generation,i)),timeout=5)
    grants.close()


def reject(op):
    try:
        op()
    except ValueError:
        return
    raise AssertionError("invalid input accepted")


def boundaries(archive):
    packet=archive.packet(1,1,0)
    for data in (b"",packet[:-1],packet+b"x",packet[:-1]+bytes([packet[-1]^1])):
        reject(lambda:archive.decode(data))
    for pos in (3,4,20,36,69,75,101):
        body=bytearray(packet[:-4])
        body[pos]^=1
        if pos==69:
            body[pos:pos+4]=bytes(4)
        data=bytes(body)+struct.pack(">I",crc32(body))
        reject(lambda:archive.decode(data))
    reject(lambda:archive.packet(True,1,0))
    win=Receiver(archive)
    win.begin()
    reject(win.begin)
    reject(lambda:win.reconnect(1))
    assert win.accept(archive.packet(1,1,1))=="wrong_record"
    assert win.accept(archive.packet(2,2,0))=="wrong_generation"
    assert win.accept(packet)=="history_match"
    reject(lambda:win.cancel(1))
    assert win.finish()==("history_match","unresolved_unknown")
    assert win.accept(archive.packet(2,1,0))=="closed"
    # Trust boundary: a sender allowed to assert another valid identity is indistinguishable.
    forged=bytearray(packet[:-4])
    forged[68]=2
    forged=bytes(forged)+struct.pack(">I",crc32(forged))
    assert forged==archive.packet(2,1,0)
    assert archive.decode(forged).publisher==2


def trial():
    session,replay=uuid4().hex,uuid4().hex
    raw=fixture(True)
    archive=Archive(raw,session,replay)
    boundaries(archive)
    owner=Receiver(archive)
    ctx=mp.get_context("spawn")
    output=ctx.Queue(4)
    workers=[]
    pipes=[]
    counts={"ordinary":0,"packet":0}
    sizes=dict(counts)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as temp:
        folder=Path(temp)
        try:
            for p in (1,2):
                reader,writer=ctx.Pipe(False)
                proc=ctx.Process(target=child,args=(p,session,replay,reader,output))
                proc.start()
                reader.close()
                workers.append(proc)
                pipes.append(writer)
            with (folder/"ordinary").open("xb") as plain,(folder/"packet").open("xb") as packets:
                for i,line in enumerate(archive.lines):
                    owner.begin()
                    for pipe in pipes:
                        pipe.send(i)
                    received=[]
                    for _ in range(4):
                        label,blob=output.get(timeout=10)
                        counts[label]+=1
                        sizes[label]+=len(blob)
                        stream=plain if label=="ordinary" else packets
                        stream.write(struct.pack(">I",len(blob))+blob)
                        if label=="ordinary":
                            assert blob==line
                        else:
                            received.append(blob)
                    assert len(received)==2 and {archive.decode(x).publisher for x in received}=={1,2}
                    if i==4:
                        owner.cancel(1)
                        old=next(x for x in received if archive.decode(x).publisher==1)
                    if i==5:
                        assert owner.accept(old)=="wrong_generation"
                    for b in reversed(received):
                        if owner.accept(b)=="history_match":
                            assert owner.accept(b)=="duplicate"
                        else:
                            assert owner.accept(b)=="cancelled_unknown"
                    expected="cancelled_unknown" if i==4 else "history_match"
                    assert owner.finish()==(expected,"history_match")
                    if i==4:
                        owner.reconnect(1)
            for proc in workers:
                proc.join(8)
                assert proc.exitcode==0
            assert counts=={"ordinary":18,"packet":18}
            stored={k:(folder/k).stat().st_size for k in counts}
            assert stored=={k:v+72 for k,v in sizes.items()}
            assert sizes["packet"]==SIZE*18
            return dict(platform=sys.platform,counts=counts,payload=sizes,stored=stored,archive=len(raw),
                        matched=17,cancelledUnknown=1,ordinaryUnattributed=18,retry=False,
                        lifetime="one replay",trustedIdentityOnly=True)
        finally:
            for pipe in pipes:
                pipe.close()
            for proc in workers:
                if proc.is_alive():
                    proc.terminate()
                    proc.join(3)
            output.close()


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    print(json.dumps(trial()))
