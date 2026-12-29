# SPDX-License-Identifier: MIT
"""RWI1 vs H4. Use an extracted H4 kit with its compiled room-pull."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"tools"),str(ROOT/"tests")]
from sdk_reconnect import fixture
import rove_window as w

PIN = "98a37b4429e60a67392f6c9217abc5d4084f1326dcc5950c159a732aad8356bf"
PY = [sys.executable, "-I", "-B"]


def reject(call, reason):
    try:
        call()
    except ValueError as exc:
        assert str(exc) == reason, (str(exc),reason)
        return
    raise AssertionError(reason)


def client(kit, root, index_pin, mode, name, generation, count, action):
    start = time.perf_counter_ns()
    archive = root/"original.rvr"
    journal = root/(mode+name+".rcp")
    exe = kit/("room-pull.exe" if sys.platform=="win32" else "room-pull")
    generation = int(generation)
    if mode=="h4":
        sys.path.insert(0,str(kit))
        import rove_sdk
        assert Path(rove_sdk.__file__).resolve().parent == kit/"rove_sdk"
        owner = rove_sdk.Snapshot.open(archive,PIN).progress("fixed",journal,create=generation==1)
        args = dict(snapshot=True)
    else:
        options = dict(index=root/"list.rwi",index_sha=index_pin) if mode=="window" else {}
        owner = w.Window(archive,journal,"fixed",PIN,0,consumer=name,create=generation==1,**options)
        args = {}
    with owner as r:
        if action=="retry":
            prior = r.status()
            assert prior["unknown"]==5
            reject(lambda:r.connect(exe,generation,**args),"unknown_requires_explicit_retry")
            assert r.status()==prior
        r.connect(exe,generation,retry_unknown=action=="retry",**args)
        ready = time.perf_counter_ns()-start
        items = []
        for j in range(int(count)):
            item = r.next()
            items.append(asdict(item.sample))
            if action!="interrupt" or j+1<int(count):
                assert r.confirm(item).sequence == item.sample.sequence
        status = r.status()
        if mode=="h4":
            status["logical_B"] = sum(v for k,v in status.items() if k.endswith("_B"))
    print(json.dumps(dict(**status,items=items,ready_ns=ready,action=action,mode=mode)))


def exercise(root, kit):
    archive = root/"original.rvr"
    index = root/"list.rwi"
    raw = fixture()
    archive.write_bytes(raw)
    assert hashlib.sha256(raw).hexdigest()==PIN
    samples = [asdict(m) for m in w.recording(raw)]
    cmd = PY+[str(ROOT/"tools"/"rove_window.py"),str(archive),"fixed",PIN]
    start = time.perf_counter_ns()
    report = sp.check_output(cmd+["build",str(index)],timeout=30)
    build = json.loads(report)
    build.update(process_ns=time.perf_counter_ns()-start, report_B=len(report))
    pin = build["index_sha"]
    assert w.build(archive,root/"rebuilt.rwi","fixed",PIN)["index_sha"] == pin
    results = []
    for mode in ("h4","full","window"):
        for name, gen, count, action, seq in [
                ("a",1,8,"normal",range(1,9)), ("b",1,5,"interrupt",range(1,6)),
                ("b",2,4,"retry",range(5,9))]:
            start = time.perf_counter_ns()
            report = sp.check_output(PY+[__file__,str(kit),str(root),pin,mode,name,
                                          str(gen),str(count),action],timeout=60)
            elapsed = time.perf_counter_ns()-start
            r = json.loads(report)
            assert r.pop("items")==[samples[i-1] for i in seq]
            assert r["confirmed"]==(4 if count==5 else 8)
            assert r["unknown"]==(5 if count==5 else None)
            r.update(process_ns=elapsed,report_B=len(report),sequences=list(seq))
            results.append(r)
    for mode in ("full","window"):
        first,second,last = [r for r in results if r["mode"]==mode]
        assert first["identity"]!=second["identity"]==last["identity"]
    assert [r["logical_B"] for r in results[:3]] == [591608,590956,591328]
    exe = kit/("room-pull.exe" if sys.platform=="win32" else "room-pull")
    j = root/"second.rcp"
    cli = cmd+["read",str(exe),str(j),"1","1","--consumer","second","--create","--limit","1","--window",str(index),pin]
    lines = sp.check_output(cli,timeout=20).splitlines()
    assert json.loads(lines[0])["sample"] == samples[64]
    assert json.loads(lines[1])["scope"]=="window"
    with w.Window(archive,j,"fixed",PIN,1,consumer="second") as r:
        assert r.receipt(65).key.endswith("/65") and r.receipt(65).state=="confirmed"
        reject(lambda:r.receipt(1),"sequence")
        r.connect(exe,2)
        item = r.next()
        assert asdict(item.sample)==samples[65]
        ack = r.confirm(item)
        assert ack.sequence==66 and ack.key.endswith("/66") and ack == r.receipt(66)
    before = j.read_bytes()
    reject(lambda:w.Window(archive,j,"fixed",PIN,1,consumer="wrong"),"source_archive_or_version")
    reject(lambda:w.Window(archive,j,"fixed",PIN,0,consumer="second"),"source_archive_or_version")
    reject(lambda:w.Window(archive,j,"other",PIN,1,consumer="second"),"source_archive_or_version")
    assert j.read_bytes()==before
    bad = root/"damaged.rvr"
    def attempt(path=archive, source="fixed", idx=index, archive_pin=PIN, index_pin=pin):
        with w.Window(path,root/"unexpected.rcp",source,archive_pin,0,consumer="second",create=True,
                      index=idx,index_sha=index_pin):
            pass
    reject(lambda:attempt(source="other"),"index_identity")
    reject(lambda:attempt(archive_pin="0"*64),"index_identity")
    reject(lambda:attempt(index_pin=None),"index_pin")
    corrupt = root/"damaged.rwi"
    corrupt.write_bytes(index.read_bytes()[:-1]+bytes([index.read_bytes()[-1]^1]))
    reject(lambda:attempt(idx=corrupt),"index_pin")
    bad.write_bytes(raw[:-1])
    reject(lambda:attempt(path=bad),"archive_size")
    bad.write_bytes(raw[:100]+bytes([raw[100]^1])+raw[101:])
    reject(lambda:attempt(path=bad),"chunk_digest")
    reject(lambda:attempt(path=bad,idx=None,index_pin=None),"archive_digest")
    bad.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
    reject(lambda:attempt(path=bad,idx=None,index_pin=None),"archive_digest")
    with w.Window(bad,root/"remote_damage.rcp","fixed",PIN,0,consumer="second",create=True,index=index,index_sha=pin) as r:
        r.connect(exe,1)
        sample = r.next()
        assert asdict(sample.sample)==samples[0] and r.status()["scope"]=="window"
        r.confirm(sample)
    reject(lambda:w.Window(bad,root/"unexpected.rcp","fixed",PIN,63,consumer="second",create=True,
                           index=index,index_sha=pin),"chunk_digest")
    short = root/"short.rvr"
    partial = w.block(w.struct.pack("<4sII",b"RVR1",48,65))+raw[16:16+65*48]
    short.write_bytes(partial)
    small_pin = hashlib.sha256(partial).hexdigest()
    small_idx = root/"short.rwi"
    short_hash = w.build(short,small_idx,"fixed",small_pin)["index_sha"]
    with w.Window(short,root/"end.rcp","fixed",small_pin,1,consumer="end",create=True,
                  index=small_idx,index_sha=short_hash) as end:
        end.connect(exe,1)
        last = end.next()
        assert asdict(last.sample)==samples[64]
        end.confirm(last)
        assert end.next() is None
    assert not (root/"unexpected.rcp").exists() and archive.read_bytes()==raw
    print(json.dumps(dict(platform=sys.platform,archive_sha=PIN,build=build,runs=results,
                          distant_corruption="full rejected, window 0 read, window 63 rejected",
                          cross_scope=[65,66])))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    kit = Path(sys.argv[1]).resolve()
    if len(sys.argv)>2:
        client(kit,Path(sys.argv[2]),*sys.argv[3:])
    else:
        with tempfile.TemporaryDirectory(dir="build/window") as folder:
            exercise(Path(folder),kit)
