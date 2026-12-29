# SPDX-License-Identifier: MIT
"""ROC1 fixed simulation. A live source spool survives the routing/recording owner."""
import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter_ns
from uuid import uuid4
from zlib import crc32

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if (ROOT/"rove_observation").is_dir():
    from rove_observation import rove_node as rn
else:
    from tools import rove_node as rn

BASE = ROOT/"build"/"owner-recovery"
PIN = "820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
CUTS = ("normal","torn","intent","callback","receipt","sealed","renamed","committed")
PY = [sys.executable,"-I","-B","-S",str(Path(__file__).resolve())]


def require(ok, code):
    if not ok:
        raise ValueError(code)


def folder(sid):
    require(type(sid) is str and re.fullmatch("[0-9a-f]{32}",sid),"session")
    root = BASE/sid
    require(root.resolve()==root,"root")
    return root


def load(path):
    require(path.resolve()==path and path.is_file(),"missing")
    with path.open("rb") as f:
        data=f.read(2049)
    require(len(data)<=2048,"oversize")
    return data


def save(f,data):
    require(f.write(data)==len(data),"short_write")
    f.flush()
    os.fsync(f.fileno())


def create(path,data):
    with path.open("xb") as f:
        save(f,data)


def pack(lines):
    body=b"".join(lines)
    raw=b"RN1-HISTORY\n"+body+b"END "+sha256(body).hexdigest().encode()+b"\n"
    require(sha256(raw).hexdigest()==PIN and len(list(rn.history(raw.splitlines(True))))==9,"archive")
    return raw


def source(raw):
    lines=raw.splitlines(True)
    require(len(lines)==15 and lines[:4]==[b"RGD1 /lab/source configured sim_ns 2\n",
        b"TOPIC /room/temp 1 temperature/1 mC 6\n",b"TOPIC /room/humidity 2 humidity/1 m%RH 3\n",
        b"STATE 1 active 0\n"] and lines[-2]==b"STATE 2 closed 52000000\n","source_shape")
    require(lines[-1]==f"END {crc32(b''.join(lines[:-1]))}\n".encode(),"source_crc")
    return pack(lines[4:13])


def key(sid,n):
    return f"ROC1 {sid} 1 {n} ".encode()


def owner(sid,cut,receipts):
    root=folder(sid)
    # Exclusive claim remains after abrupt exit. No second live pass for this session.
    create(root/"claim",key(sid,0)+str(int(receipts)).encode()+b"\n")
    part=root/"live.part"
    with part.open("xb") as out:
        save(out,b"RN1-HISTORY\n")
        lines=[]
        for n in range(1,10):
            line=sys.stdin.buffer.readline(129)
            row=rn.decode(line)
            fault=n==3
            if fault and cut=="torn":
                save(out,line[:-2])
                os._exit(41)
            save(out,line)
            lines.append(line)
            if row["visible"]-row["capture"]>=8000000:
                continue
            if receipts:
                create(root/f"{n}.intent",key(sid,n)+b"INTENT\n")
            if fault and cut=="intent":
                os._exit(42)
            # Synthetic callback probe, deliberately independent of the ack files.
            # Recovery must never consult this probe or invoke this callback.
            with (root/"probe").open("ab") as probe:
                save(probe,f"{n} {row['value']}\n".encode())
            if fault and cut=="callback":
                os._exit(43)
            if receipts:
                create(root/f"{n}.ack",key(sid,n)+b"DONE\n")
            if fault and cut=="receipt":
                os._exit(44)
        require(sys.stdin.buffer.readline(10)==b"SEAL\n","source_incomplete")
        save(out,pack(lines).splitlines(True)[-1])
    if cut=="sealed":
        os._exit(45)
    part.replace(root/"live.rn1")
    if cut=="renamed":
        os._exit(46)
    create(root/"commit",key(sid,0)+PIN.encode()+b"\n")
    if cut=="committed":
        os._exit(47)


async def simulate(cut,receipts):
    require(cut in CUTS and type(receipts) is bool and
            (receipts or cut not in ("intent","receipt")),"receipts_required")
    exe=ROOT/("paced.exe" if sys.platform=="win32" else "paced")
    require(exe.resolve()==exe and exe.is_file(),"compile_paced")
    sid=uuid4().hex
    root=folder(sid)
    root.mkdir(parents=True,exist_ok=False)
    # A separate SDK-compatible prior is retained, never used to fill new rows.
    prior=ROOT/("room.exe" if sys.platform=="win32" else "room")
    require(prior.resolve()==prior and prior.is_file(),"compile_room")
    original=subprocess.run([str(prior)],input=b"RECORD RN1\n",stdout=subprocess.PIPE,
                            check=True,timeout=5).stdout
    create(root/"prior.rn1",source(original))
    procs=[]
    owner_bytes=0
    times={}
    try:
        worker=await asyncio.create_subprocess_exec(*PY,"_owner",sid,cut,str(int(receipts)),
                                                     stdin=asyncio.subprocess.PIPE)
        procs.append(worker)
        stream=await asyncio.create_subprocess_exec(str(exe),stdin=asyncio.subprocess.PIPE,
                                                    stdout=asyncio.subprocess.PIPE,limit=512)
        procs.append(stream)
        start=perf_counter_ns()
        stream.stdin.write(b"RECORD RN1\n")
        await stream.stdin.drain()
        stream.stdin.close()
        early=cut in ("torn","intent","callback","receipt")
        with (root/"source.part").open("xb") as spool:
            save(spool,key(sid,0)+b"SOURCE\n")
            for i in range(15):
                line=await stream.stdout.readline()
                require(0<len(line)<=256 and line.endswith(b"\n"),"source_truncated")
                save(spool,line)
                if 4<=i<13 and not (early and i>6):
                    worker.stdin.write(line)
                    await worker.stdin.drain()
                    owner_bytes+=len(line)
                if i==6 and early:
                    await worker.wait()
                    times["exit"]=perf_counter_ns()-start
                    require(times["exit"]<1000000000,"missed_cut")
                if i==7:
                    times["nextGroup"]=perf_counter_ns()-start
        require(not await stream.stdout.read(1) and await stream.wait()==0,"source_exit")
        times["sourceEnd"]=perf_counter_ns()-start
        staged=load(root/"source.part")
        source(staged.split(b"\n",1)[1])
        (root/"source.part").replace(root/"source.rgd")
        if not early:
            worker.stdin.write(b"SEAL\n")
            await worker.stdin.drain()
            owner_bytes+=5
            await worker.wait()
            times["exit"]=perf_counter_ns()-start
        worker.stdin.close()
        require(worker.returncode==(0 if cut=="normal" else 40+CUTS.index(cut)),"unexpected_exit")
        return dict(session=sid,cut=cut,exit=worker.returncode,hostNs=times,
                    sourceBytes=len(staged),ownerPipe=owner_bytes,sourcePipe=len(staged.split(b"\n",1)[1])+11,
                    liveStored=sum(p.stat().st_size for p in root.iterdir()),receipts=receipts)
    finally:
        for p in procs:
            if p.returncode is None:
                try:
                    p.kill()
                except ProcessLookupError:
                    pass
                await p.wait()


def inspect(sid,rebuild=False,mark=lambda stage: None):
    mark("prior")
    root=folder(sid)
    prior=load(root/"prior.rn1")
    require(sha256(prior).hexdigest()==PIN and len(list(rn.history(prior.splitlines(True))))==9,"prior")
    header=key(sid,0)
    mark("claim")
    claim=load(root/"claim")
    require(claim in (header+b"0\n",header+b"1\n"),"owner")
    enabled=claim==header+b"1\n"
    mark("source")
    spool=load(root/"source.rgd")
    require(spool.startswith(header+b"SOURCE\n"),"other_source")
    expected=source(spool.split(b"\n",1)[1])
    mark("live")
    part,final,seal=(root/x for x in ("live.part","live.rn1","commit"))
    require(part.exists()!=final.exists(),"ambiguous_archive")
    live=load(part if part.exists() else final)
    require(expected.startswith(live) and live.startswith(b"RN1-HISTORY\n"),"damaged_archive")
    count=sum(l.startswith(b"RN1 ") and l.endswith(b"\n") for l in live.splitlines(True))
    if seal.exists():
        require(final.is_file() and live==expected and load(seal)==header+PIN.encode()+b"\n","bad_commit")
        state="committed"
    elif live==expected:
        state="uncommitted" if part.exists() else "renamed_unknown"
    else:
        require(part.exists(),"bad_final")
        state="prefix" if live.endswith(b"\n") else "truncated"
    mark("receipts")
    receipts=[]
    for n in range(1,10):
        intent,ack=root/f"{n}.intent",root/f"{n}.ack"
        if intent.exists() or ack.exists():
            require(enabled and n<=count and n!=6 and load(intent)==key(sid,n)+b"INTENT\n","bad_intent")
            if ack.exists():
                require(load(ack)==key(sid,n)+b"DONE\n","bad_ack")
                receipts.append(n)
    mark("check_destination")
    recovered=root/"recovered.rn1"
    if rebuild and state!="committed" and not recovered.exists():
        tmp=root/"recovery.part"
        mark("exclusive_open")
        with tmp.open("xb") as f:
            mark("write")
            require(f.write(expected)==len(expected),"short_write")
            mark("flush")
            f.flush()
            mark("fsync")
            os.fsync(f.fileno())
            mark("close")
        mark("verify_temp")
        require(load(tmp)==expected,"recovery_write")
        mark("rename")
        tmp.replace(recovered)
    mark("verify_final")
    if recovered.exists():
        require(load(recovered)==expected,"bad_recovery")
    mark("complete")
    return dict(schema="ROC1",session=sid,priorRows=9,sourceRows=9,ownerState=state,
                fullRows=count,missingFromLive=list(range(count+1,10)),confirmed=receipts,
                unknown=[n for n in range(1,10) if n not in receipts],sourceExpired=[6],
                recoveredRows=9 if recovered.exists() else 0,retry=False,callbacksInvoked=0)


def trace_phase(stage):
    print("ROC1_PHASE",stage,perf_counter_ns(),file=sys.stderr,flush=True)


def main():
    if len(sys.argv)==5 and sys.argv[1]=="_owner":
        sid,cut,mode=sys.argv[2:]
        require(cut in CUTS and mode in ("0","1") and folder(sid).is_dir(),"worker")
        owner(sid,cut,mode=="1")
        return
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    sub=p.add_subparsers(dest="op",required=True)
    sim=sub.add_parser("simulate")
    sim.add_argument("--cut",choices=CUTS,default="normal")
    sim.add_argument("--receipts",action="store_true")
    for op in ("inspect","recover"):
        reader=sub.add_parser(op)
        reader.add_argument("session")
        reader.add_argument("--trace",action="store_true",help="write bounded phase timestamps to stderr")
    a=p.parse_args()
    result=(asyncio.run(asyncio.wait_for(simulate(a.cut,a.receipts),18)) if a.op=="simulate"
            else inspect(a.session,a.op=="recover",trace_phase) if a.trace
            else inspect(a.session,a.op=="recover"))
    print(json.dumps(result,separators=(",",":")))


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError,asyncio.TimeoutError,subprocess.SubprocessError) as exc:
        print("ROC1 unavailable",str(exc) if isinstance(exc,ValueError) else type(exc).__name__,
              "No retry. Preserve this session.",file=sys.stderr)
        sys.exit(2)
