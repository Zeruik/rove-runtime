# SPDX-License-Identifier: MIT
"""RSR1 process-level acceptance on the exact SDK Preview 2 source archive."""
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter_ns
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/"tests")]
from observation_package import unpack, compile_example, EXT
from tools.room_bundle import build

ZIP = "a4b39f767a0b2b1243bb7770f445c675ea09f6c48dc1a4b4d6aa0e2891142367"
PIN = "820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
OVERLAY = ("examples/room_restart.py","examples/room_lifecycle.py","examples/room_receipt.cpp",
           "include/rove/room_lifecycle.hpp","tests/room_lifecycle.py","tests/room_trace.py")
PY = [sys.executable,"-I","-B","-S"]
CLI = PY+["examples/room_restart.py"]


def call(root, args, expected=0, data=None):
    result = subprocess.run(args, cwd=root, input=data, capture_output=True, timeout=40)
    if result.returncode != expected:
        raise RuntimeError((result.returncode, result.stderr.decode(errors="replace")[-450:]))
    return result.stdout


def installed(root):
    path = ROOT/"build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip"
    if not path.exists():
        path = root.parent/"original.zip"
        path.write_bytes(build())
    unpack(path, ZIP, root)
    for name in OVERLAY:
        assert not (root/name).exists()
        shutil.copyfile(ROOT/name, root/name)
    for name, src in (("room","room_observe"),("verify","room_receipt")):
        binary = compile_example(root, name, src)
        if binary.parent != root:
            shutil.copyfile(binary, root/binary.name)
    return path


def run(root, enabled):
    start = perf_counter_ns()
    output = call(root, CLI+["record"]+(["--evidence"] if enabled else []))
    record = json.loads(output)
    assert record["liveCounts"] == [5,2] and not record["retry"]
    session, cursor = record["session"], record["cursor"]
    archive = root/"build/room-lifecycle"/(session+".rn1")
    assert sha256(archive.read_bytes()).hexdigest() == PIN
    assert archive.with_suffix(".rsl").exists() == enabled
    assert sum(p.stat().st_size for p in archive.parent.glob(session+".*")) == record["stored"]
    rows, cursor_bytes, reads, returned = [], 0, 0, len(output)
    for _ in range(3):
        cursor_bytes += len(cursor)
        raw = call(root, CLI+["read",cursor])
        returned += len(raw)
        page = json.loads(raw)
        assert page["session"] == session and not page["retry"] and page["historical"]
        assert page["evidence"] == ("matched" if enabled else "off")
        rows.extend(page["records"])
        reads += page["read"]
        cursor = page["next"]
    elapsed = perf_counter_ns()-start
    assert cursor is None and len(rows)==9 and all(r["event"]=="history" for r in rows)
    assert [(r["kind"],r["seq"]) for r in rows] == [(1,1),(2,1),(1,2),(1,3),(2,2),(1,4),(1,5),(2,3),(1,6)]
    ok = [(r["kind"],r["seq"]) for r in rows if r["priorProcessing"]=="confirmed"]
    assert ok == ([(1,1),(2,1),(1,3),(1,5),(1,6)] if enabled else [])
    assert [r["receiptGeneration"] for r in rows] == ([1,1,1,2,1,None,2,None,2] if enabled else [None]*9)
    assert reads == 3*(389+record["stored"]) and record["read"] == 1167
    files = record["written"]+record["read"]+reads
    pipe = sum(record["producerPipe"].values())
    costs = dict(enabled=enabled, stored=record["stored"], fileIO=files, producerPipe=pipe,
                 stdout=returned, cursorInput=cursor_bytes, logical=files+pipe+returned+cursor_bytes,
                 wallNs=elapsed, rows=len(rows), confirmed=len(ok), unknown=9-len(ok))
    return record["cursor"], archive, costs


def faults(root, first, second):
    key, path, _ = first
    other, alt, _ = second
    assert path.read_bytes()==alt.read_bytes() and key!=other
    side = path.with_suffix(".rsl")
    good = side.read_bytes()
    trace = call(root, CLI+["trace",key])
    assert trace==good
    response = call(root, [root/("verify"+EXT)], data=trace)
    assert b"unknownTickets=2" in response

    def unknown(cursor, reason):
        report = json.loads(call(root, CLI+["read",cursor]))
        assert report["evidence"]==reason and not report["retry"]
        assert all(r["priorProcessing"]=="unknown" for r in report["records"])

    def rebound(raw):
        return key.replace(sha256(good).hexdigest(),sha256(raw).hexdigest())
    def corrupt(raw, rebind=False):
        assert raw!=good
        side.write_bytes(raw)
        unknown(rebound(raw) if rebind else key,"rejected")
    unknown(key.replace(key.split(":")[2],"0"*64),"rejected")
    side.rename(side.with_suffix(".pending"))
    unknown(key,"missing")
    corrupt(good[:-10])
    corrupt(alt.with_suffix(".rsl").read_bytes(),True)
    corrupt(good.replace(b" 1 1 stale 2",b" 1 1 confirmed 2"),True)
    corrupt(good.replace(b" 1 2 observation 3",b" 1 1 observation 3"),True)
    corrupt(good.replace(b" 2 1 inactive 2",b" 2 1 confirmed 2"),True)
    corrupt(good.replace(b" 1 1 duplicate 1",b" 1 1 confirmed 1"),True)
    side.write_bytes(good)
    for malformed in (key[:-1]+"1",key.replace("RSR1","RSR2"),"../archive",other.replace(other.split(":")[1],"0"*32)):
        call(root, CLI+["read",malformed],2)
    # Damage only an isolated copy. Leave the successful RN1 inputs intact.
    fake = path.parent/("f"*32+".rn1")
    with fake.open("xb") as out:
        out.write(path.read_bytes()[:-1])
    call(root, CLI+["read","RSR1:"+"f"*32+":-:0"],2)
    assert sha256(path.read_bytes()).hexdigest()==PIN
    # Exit after fsync but before publication, after the producer has already closed.
    child = call(root, PY+[str(Path(__file__).resolve()),"--stop-before-commit"],37)
    pending = child.decode("ascii").strip()
    unknown(pending,"missing")
    file = path.parent/(pending.split(":")[1]+".pending")
    assert file.is_file() and not file.with_suffix(".rsl").exists()
    call(root, CLI+["trace",pending],2)
    return dict(precommit="unknown", traceBytes=len(trace), verifierReplyBytes=len(response),
                rejectedSidecars=7, missingSidecars=2, invalidReads=5)


def main():
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as work:
        root = Path(work)/"kit"
        package = installed(root)
        print(call(root,PY+["tests/room_lifecycle.py"]).decode().strip())
        print(call(root,PY+["tests/room_trace.py"]).decode().strip())
        baseline = run(root,False)
        first = run(root,True)
        second = run(root,True)
        bad = faults(root,first,second)
        with ZipFile(package) as z:
            assert all((root/name).read_bytes()==z.read(name) for name in z.namelist())
        print("RSR1 "+json.dumps(dict(platform=sys.platform,costs=[x[2] for x in (baseline,first,second)],
              faults=bad, preview2=ZIP, archive=PIN),separators=(",",":")))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if sys.argv[1:]==["--stop-before-commit"]:
        from unittest.mock import patch
        work = Path.cwd()
        assert work.name == "kit" and work.parent.parent == ROOT/"build"
        assert (work/"examples/room_restart.py").read_bytes() == (ROOT/"examples/room_restart.py").read_bytes()
        sys.path.insert(0,str(work/"examples"))
        from room_restart import record
        def stop(path, target):
            assert path.suffix==".pending" and target==path.with_suffix(".rsl")
            sid, digest = path.stem, sha256(path.read_bytes()).hexdigest()
            print(f"RSR1:{sid}:{digest}:0",flush=True)
            os._exit(37)
        with patch.object(Path, "replace", stop):
            asyncio.run(record(True))
    else:
        main()
