# SPDX-License-Identifier: MIT
"""RRC1. Finite, disposable process interruption exercise. No live endpoint."""
import argparse
import asyncio
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
from time import perf_counter_ns
from uuid import uuid4
from zlib import crc32

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
if (ROOT/"rove_observation").is_dir():
    from rove_observation import rove_node as rn
else:
    from tools import rove_node as rn

PIN="820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
BASE=ROOT/"build"/"room-cuts"
CASES=("normal","subscriber-before","subscriber-after","writer-before","writer-torn",
       "writer-rename","writer-after","both-before","both-after")
PY=(sys.executable,"-I","-B","-S")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def pack(lines):
    out=BytesIO()
    rec=rn.Recorder(out)
    for line in lines:
        rec.append(line)
    rec.finish()
    raw=out.getvalue()
    check(sha256(raw).hexdigest()==PIN,"wrong_recording")
    return raw


def reference():
    # A separate prior recording, never a repair source.
    rows=[]
    for i in range(6):
        t=i*10000000
        rows.append(f"RN1 lab 1 {i+1} {t} {t+(8000000 if i==3 else 1000000)} {21000+i*100}\n".encode())
        if not i%2:
            rows.append(f"RN1 lab 2 {i//2+1} {t} {t+1000000} {45000+i*50}\n".encode())
    return pack(rows)


async def launch(folder, *args):
    return await asyncio.create_subprocess_exec(*args,cwd=folder,limit=512,
        stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)


async def finish(p, expected):
    p.stdin.close()
    check(await asyncio.wait_for(p.wait(),4)==expected,"child_exit")
    check(not await p.stdout.read(1),"unexpected_tail")


async def exercise(folder,case,evidence):
    sid=uuid4().hex
    prior=folder/"prior.rn1"
    with prior.open("xb") as f:
        check(f.write(reference())==389,"prior")
    who,_,cut=case.partition("-")
    lost={"writer","subscriber"} if who=="both" else {who}
    if who=="normal":
        lost.clear()
    peers={}
    children=[]
    standby=[]
    pipe=dict(source=0,writer=0,subscriber=0)
    written,delivery,times=[],[],{}
    source=ROOT/("paced.exe" if sys.platform=="win32" else "paced")
    check(source.resolve()==source and source.is_file(),"compile_paced_first")

    async def expect(role,data):
        line=await peers[role][0].stdout.readline()
        check(line==data+b"\n","wrong_reply")
        pipe[role]+=len(line)

    async def open_peer(role,epoch):
        fault=cut if epoch==1 and role in lost else "none"
        p=await launch(folder,*PY,str(ROOT/"examples"/"room_cut_worker.py"),
                       role,sid,str(epoch),fault,str(int(evidence)))
        children.append(p)
        ready=await asyncio.wait_for(p.stdout.readline(),4)
        check(ready==f"READY {sid} {epoch}\n".encode(),"handshake")
        pipe[role]+=len(ready)
        return role,(p,epoch)

    async def dispatch(role,n,line):
        table=written if role=="writer" else delivery
        if role not in peers:
            table.append("gap")
            return
        p,epoch=peers[role]
        key=f"RRC1 {sid} {epoch} {n}".encode()
        packet=key+b" "+line
        pipe[role]+=len(packet)
        p.stdin.write(packet)
        await p.stdin.drain()
        fail=role in lost and n==3
        if role=="writer":
            if fail and cut!="after":
                table.append("unknown")
            else:
                await expect(role,b"STORED "+key)
                table.append("ack")
            code={"rename":32,"after":33}.get(cut,31)
        else:
            row=rn.decode(line)
            if row["visible"]-row["capture"]>=8000000:
                await expect(role,b"EXPIRED "+key)
                table.append("expired")
            else:
                await expect(role,b"ENTER "+key)
                if evidence and not fail:
                    await expect(role,b"DONE "+key+b" "+format(row["value"]/1000,".3f").encode())
                    table.append("confirmed")
                else:
                    table.append("entered_unknown")
            code=37
        if fail:
            await finish(p,code)
            del peers[role]
            times[role+"Exit"]=perf_counter_ns()-start
            check(times[role+"Exit"]<1000000000,"missed_cut")

    try:
        for role in ("writer","subscriber"):
            name,peer=await open_peer(role,1)
            peers[name]=peer
        producer=await launch(folder,str(source))
        children.append(producer)
        checksum=0

        async def source_line():
            nonlocal checksum
            data=await producer.stdout.readline()
            check(0<len(data)<=256 and data.endswith(b"\n"),"source_truncated")
            pipe["source"]+=len(data)
            checksum=crc32(data,checksum)
            return data

        for expected in (b"RGD1 /lab/source configured sim_ns 2",b"TOPIC /room/temp 1 temperature/1 mC 6",
                         b"TOPIC /room/humidity 2 humidity/1 m%RH 3"):
            check(await source_line()==expected+b"\n","descriptor")
        start=perf_counter_ns()
        producer.stdin.write(b"RECORD RN1\n")
        pipe["source"]+=11
        await producer.stdin.drain()
        producer.stdin.close()
        check(await source_line()==b"STATE 1 active 0\n","state")
        digest=sha256()
        for n in range(1,10):
            line=await source_line()
            rn.decode(line)
            digest.update(line)
            if n==4:
                times["nextGroup"]=perf_counter_ns()-start
            order=("subscriber","writer") if n==3 and cut=="before" else ("writer","subscriber")
            for role in order:
                await dispatch(role,n,line)
            if n==3 and lost:
                # Warm only after reaping the old workers. Standbys have no data route.
                standby=[asyncio.create_task(open_peer(role,2)) for role in sorted(lost)]
            if n==5 and lost:
                peers.update(await asyncio.gather(*standby))
                times["ready"]=perf_counter_ns()-start
                check(times["ready"]<1500000000,"missed_rejoin")
        check(await source_line()==b"STATE 2 closed 52000000\n","close")
        end=await producer.stdout.readline()
        pipe["source"]+=len(end)
        check(end==f"END {checksum}\n".encode(),"source_crc")
        await finish(producer,0)
        check(digest.hexdigest()=="5c1b1d10530eba14e2b1d10729cdd8e458f42379bf6a2080b3a2fc847fcda7aa","source_identity")
        times["sourceClosed"]=perf_counter_ns()-start
        for p,epoch in peers.values():
            await finish(p,0)
        # Only compact complete, acknowledged segments. Never copy from prior.
        extra=0
        if written==["ack"]*9:
            lines=[]
            for i in range(1,10):
                data=(folder/f"{i}.row").read_bytes()
                extra+=len(data)
                header=f"RRC1 {sid} 1 {i} ".encode()
                check(data.startswith(header),"wrong_epoch")
                lines.append(data[len(header):])
            with (folder/"current.rn1").open("xb") as out:
                check(out.write(pack(lines))==389,"short_archive")
        scanner=await launch(folder,*PY,str(ROOT/"examples"/"room_scan.py"),sid)
        children.append(scanner)
        raw=await scanner.stdout.readline()
        await finish(scanner,0)
        result=json.loads(raw)
        check(result["priorRows"]==9 and result["stored"]<=2048,"quota")
        for name in ("prior.rn1","current.rn1"):
            if (folder/name).exists():
                with (folder/name).open("rb") as stream:
                    check(len(list(rn.history(stream)))==9,"bad_history")
        archive_reads=389*(1+int(result["currentRows"] is not None))
        return dict(schema="RRC1",case=case,evidence=evidence,pipe=pipe,scanOutput=len(raw),
                    fileIO=2*result["stored"]+extra+archive_reads,writeAck=written,
                    subscription=delivery,hostNs=times,sourceRows=9,retry=False,**result)
    finally:
        if standby:
            await asyncio.gather(*standby,return_exceptions=True)
        for p in children:
            if p.returncode is None:
                try:
                    p.kill()
                except ProcessLookupError:
                    pass
                await p.wait()


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--case",choices=CASES,default="normal")
    parser.add_argument("--evidence",action="store_true")
    args=parser.parse_args()
    check(BASE.resolve()==BASE,"root")
    BASE.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        result=asyncio.run(asyncio.wait_for(exercise(Path(tmp),args.case,args.evidence),16))
        sys.stdout.buffer.write((json.dumps(result,separators=(",",":"))+"\n").encode())


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError,TimeoutError,asyncio.TimeoutError) as e:
        sys.exit("RRC1 incomplete, no retry: "+(str(e) if isinstance(e,ValueError) else type(e).__name__))
