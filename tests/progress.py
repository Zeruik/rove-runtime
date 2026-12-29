# SPDX-License-Identifier: MIT
"""Local H3 synthetic process exits and receipt integrity checks."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import tracemalloc
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from rove_progress import Progress, ENTRY, HEADER
from rove_reader import recording

SOURCE = "room.temperature"
ARCHIVE = json.loads((ROOT/"evidence/handoff.json").read_text())["files"]["room.rvr"]


def denied(func,*args,**kwargs):
    try:
        func(*args,**kwargs)
    except (ValueError,OSError) as e:
        return str(e) if isinstance(e,ValueError) else type(e).__name__
    raise AssertionError("unexpected acceptance")


def worker(exe,archive,journal,mode,gen):
    cpu = time.process_time_ns()
    tracemalloc.start()
    raw = archive.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==ARCHIVE
    with Progress(raw,SOURCE,journal,create=gen==1) as r:
        initial = r.status()
        seen = []
        def emit():
            result = dict(start=initial, end=r.status(), seen=seen, key=r.receipt(7).key,
                          state=r.receipt(7).state, cpu_ns=time.process_time_ns()-cpu,
                          peak_python_B=tracemalloc.get_traced_memory()[1])
            print(json.dumps(result),flush=True)

        if gen==2:
            assert denied(r.connect,exe,1)=="generation"
            if initial["unknown"]:
                assert denied(r.connect,exe,2)=="unknown_requires_explicit_retry"
        r.connect(exe,gen,retry_unknown=bool(initial["unknown"]))
        append = r._append
        def interrupt(body):
            append(body)
            if ENTRY.unpack(body)[2]==7 and (
                    (mode=="before" and body[:4]==b"PEND") or
                    (mode=="committed" and body[:4]==b"DONE")):
                emit()
                os._exit(73)
        if gen==1:
            r._append = interrupt
        while (item:=r.next()) is not None:
            n = item.sample.sequence
            seen.append(n)
            if n==7 and gen==1 and mode=="processed":
                emit()
                os._exit(73)
            receipt = r.confirm(item)
            assert receipt.state=="confirmed" and receipt.sequence==n
            if n==7 and gen==1 and mode=="clean":
                break
        emit()


def execute(exe,archive,path,mode):
    pieces = []
    elapsed = time.perf_counter_ns()
    stdout_B = 0
    for gen in range(1,2 if mode=="normal" else 3):
        proc = subprocess.run([sys.executable,"-I","-B",__file__,"--worker",str(exe),
                               str(archive),str(path),mode,str(gen)],capture_output=True,timeout=30)
        crash = gen==1 and mode in ("before","processed","committed")
        if proc.returncode != (73 if crash else 0):
            raise RuntimeError(proc.stderr.decode(errors="replace"))
        pieces.append(json.loads(proc.stdout))
        stdout_B += len(proc.stdout)
    elapsed = time.perf_counter_ns()-elapsed
    assert pieces[-1]["end"]["confirmed"]==20
    if len(pieces)>1:
        a,b = pieces
        uncertain = mode in ("before","processed")
        assert a["key"]==b["key"] and b["start"]["unknown"]==(7 if uncertain else None)
        assert a["state"]==("unknown" if uncertain else "confirmed")
        assert b["seen"][0]==(7 if uncertain else 8)
    assert sum((p["seen"] for p in pieces),[])==list(range(1,8))+([7] if mode=="processed" else [])+list(range(8,21))
    totals = {k:sum(p["end"][k] for p in pieces) for k in
              ("archive_B","credit_B","reply_B","journal_read_B","journal_written_B")}
    assert totals["journal_written_B"]==path.stat().st_size
    assert totals["credit_B"]==24*(20+int(mode in ("before","processed")))
    assert totals["reply_B"]==3*totals["credit_B"]
    return dict(mode=mode,wall_ns=elapsed,worker_cpu_ns=sum(p["cpu_ns"] for p in pieces),
                max_python_B=max(p["peak_python_B"] for p in pieces),trace_stdout_B=stdout_B,
                logical_B=sum(totals.values()),components=totals,workers=pieces)


def edges(exe,archive,out):
    raw=archive.read_bytes()
    path=out/"lock.rcp"
    results={}
    with Progress(raw,SOURCE,path,create=True) as r:
        proc=subprocess.run([sys.executable,"-I","-B",str(ROOT/"tools/rove_progress.py"),
                             str(archive),str(path),"--source",SOURCE],capture_output=True,timeout=10)
        assert proc.returncode==2 and not proc.stdout and b"local_io_or_busy" in proc.stderr
        results["competing_process"]="busy"
        r.connect(exe,1)
        old=r.next()
        assert denied(r.next)=="confirm_first"
    with Progress(raw,SOURCE,path) as r:
        r.connect(exe,2,retry_unknown=True)
        current=r.next()
        assert old.sample==current.sample
        results["old"]=denied(r.confirm,old)
        receipt=r.confirm(current)
        results["duplicate"]=denied(r.confirm,current)
        assert r.confirmed==1
    with Progress(raw,SOURCE,path) as r:
        assert r.receipt(1)==receipt and r.receipt(2).state=="not_delivered"
    results["wrong_source"]=denied(Progress,raw,"other",path)
    results["existing"]=denied(Progress,raw,SOURCE,path,create=True)
    results["missing"]=denied(Progress,raw,SOURCE,out/"missing.rcp")
    body=raw[-48:-12]+struct.pack("<d",0.05)
    changed=raw[:-48]+body+struct.pack("<I",zlib.crc32(body))
    assert len(recording(changed))==20
    results["changed_tail"]=denied(Progress,changed,SOURCE,path)
    blob=path.read_bytes()
    def seal(prefix,body):
        prev=int.from_bytes(prefix[-4:],"little") if prefix else 0
        return prefix+body+struct.pack("<I",zlib.crc32(body,prev))
    prefix=blob[:-52]
    for name,bad in (("version",seal(b"",b"RCP2"+blob[4:HEADER.size])),
                     ("duplicate_done",seal(blob,blob[-52:-4])),
                     ("conflict",seal(prefix,blob[-52:-36]+bytes(32))),
                     ("torn",blob[:-1]),("crc",blob[:-1]+bytes([blob[-1]^1]))):
        target=out/(name+".rcp")
        target.write_bytes(bad)
        results[name]=denied(Progress,raw,SOURCE,target)
        assert target.read_bytes()==bad
    for mode in ("short","full","sync"):
        target=out/(mode+".rcp")
        with Progress(raw,SOURCE,target,create=True) as r:
            r.connect(exe,1)
            item=r.next()
            write=os.write
            fault={"short":patch("os.write",lambda fd,data:write(fd,data[:13])),
                   "full":patch("os.write",side_effect=OSError(28,"simulated")),
                   "sync":patch("os.fsync",side_effect=OSError("simulated"))}[mode]
            with fault:
                denied(r.confirm,item)
            assert denied(r.status)=="reopen_required"
        if mode=="short":
            results[mode]=denied(Progress,raw,SOURCE,target)
        else:
            if mode=="sync":
                with patch("os.fsync",side_effect=OSError("still unavailable")):
                    results["sync_reopen"]=denied(Progress,raw,SOURCE,target)
            with Progress(raw,SOURCE,target) as r:
                results[mode]=r.receipt(1).state
    assert results["full"]=="unknown" and results["sync"]=="confirmed"
    return results


def main(exe,archive,out):
    out.mkdir()
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==ARCHIVE
    info=dict(host=sys.platform, archive=ARCHIVE, python=sys.version.split()[0])
    info["runs"]=[execute(exe,archive,out/(name+".rcp"),name)
                  for name in ("normal","clean","before","processed","committed")]
    info["edges"]=edges(exe,archive,out)
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==ARCHIVE
    print(json.dumps(info,separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if sys.argv[1]=="--worker":
        worker(*map(Path,sys.argv[2:5]),sys.argv[5],int(sys.argv[6]))
    else:
        main(*map(Path,sys.argv[1:4]))
