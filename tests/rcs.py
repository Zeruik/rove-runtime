# SPDX-License-Identifier: MIT
"""RCS1 independent clients and H4 rollback on a synthetic RVR1 file."""
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"tools"), str(ROOT/"tests")]
from window import PIN, PY, reject, fixture
from rove_session import peak
import rove_continuous as c
import rove_window as w


def child(kit, root, mode, name, gen, stop):
    start = time.perf_counter_ns()
    archive = root/"fixed.rvr"
    journal = root/(mode+name+".rcp")
    gen, stop = int(gen), int(stop)
    exe = kit/("room-pull.exe" if sys.platform=="win32" else "room-pull")
    if mode=="bounded":
        reader = c.Continuous(archive,PIN,"fixed",name,journal,create=gen==1)
        options = {}
    else:
        sys.path.insert(0,str(kit))
        import rove_sdk
        assert Path(rove_sdk.__file__).resolve().parent==kit/"rove_sdk"
        label = "fixed" if mode=="legacy" else c.binding("fixed",name)
        reader = rove_sdk.Snapshot.open(archive,PIN).progress(label,journal,create=gen==1)
        options = dict(snapshot=True)
    with reader as r:
        prior = r.status()
        if prior["unknown"]:
            assert prior["unknown"]==5
            reject(lambda:r.connect(exe,gen,**options),"unknown_requires_explicit_retry")
            assert prior==r.status()
        r.connect(exe,gen,retry_unknown=bool(prior["unknown"]),**options)
        ready = time.perf_counter_ns()-start
        frames = []
        for n in range(prior["confirmed"]+1,stop+1):
            item = r.next()
            assert item.sample.sequence==n
            frames.append(asdict(item.sample))
            if stop==5 and n==5:
                break
            assert r.confirm(item).sequence==n and r.receipt(n).state=="confirmed"
        state = r.status()
        if "logical_B" not in state:
            state["logical_B"] = sum(v for k,v in state.items() if k.endswith("_B"))
    print(json.dumps(dict(mode=mode,name=name,generation=gen,frames=frames,ready_ns=ready,
                          peak_B=peak(),cpu_ns=time.process_time_ns(),**state)))


def exercise(root, kit):
    archive = root/"fixed.rvr"
    raw = fixture()
    archive.write_bytes(raw)
    rows = [asdict(x) for x in w.recording(raw)]
    assert hashlib.sha256(raw).hexdigest()==PIN
    results = []
    def launch(mode,name,gen,last):
        args = PY+[__file__,str(kit),str(root),mode,name,str(gen),str(last)]
        start = time.perf_counter_ns()
        return sp.Popen(args,stdout=sp.PIPE),start
    def collect(pair, first, last):
        proc,start = pair
        data,_ = proc.communicate(timeout=120)
        elapsed = time.perf_counter_ns()-start
        assert proc.returncode==0
        r = json.loads(data)
        assert r.pop("frames")==rows[first-1:last]
        assert r["unknown"]==(5 if last==5 else None)
        assert r["confirmed"]==(4 if last==5 else last)
        r.update(wall_ns=elapsed,report_B=len(data),first=first,last=last)
        results.append(r)
        return r
    for mode in ("h4","bounded"):
        initial = collect(launch(mode,"b",1,5),1,5)
        a = launch(mode,"a",1,130)
        b = launch(mode,"b",2,130)
        # Drain both independent pipes so neither client waits for the other.
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(2) as pool:
            fa = pool.submit(collect,a,1,130)
            fb = pool.submit(collect,b,5,130)
            ra, rb = fa.result(), fb.result()
        assert ra["identity"] != rb["identity"] == initial["identity"]
        if mode=="bounded":
            assert ra["blocks"] == rb["blocks"] == 3
            assert rb["snapshot_B"] == ra["snapshot_B"]-4*48
    legacy = collect(launch("legacy","m",1,5),1,5)
    old, new = root/"legacym.rcp",root/"boundedm.rcp"
    frozen = old.read_bytes()
    old_pin = hashlib.sha256(frozen).hexdigest()
    params = archive,PIN,"fixed","m"
    reject(lambda:c.migrate(*params,old,"0"*64,new),"legacy_pin")
    assert not new.exists()
    cli = PY+[str(ROOT/"tools"/"rove_continuous.py"),str(archive),PIN,"fixed","m",str(new)]
    start = time.perf_counter_ns()
    report = sp.check_output(cli+["migrate",str(old),old_pin],timeout=30)
    migration = json.loads(report)
    migration.update(wall_ns=time.perf_counter_ns()-start,report_B=len(report))
    assert migration["unknown"]==5 and migration["confirmed"]==4
    assert migration["h4_source"]==c.binding("fixed","m")
    original_copy = new.read_bytes()
    try:
        c.migrate(*params,old,old_pin,new)
    except FileExistsError:
        pass
    else:
        raise AssertionError("overwritten")
    assert new.read_bytes()==original_copy
    reject(lambda:c.Continuous(archive,PIN,"fixed","x",new),"source_archive_or_version")
    reject(lambda:c.Continuous(archive,PIN,"wrong","m",new),"source_archive_or_version")
    bad = root/"bad.rcp"
    bad.write_bytes(original_copy[:-1])
    reject(lambda:c.Continuous(*params,bad),"journal_size")
    migrated = collect(launch("bounded","m",2,65),5,65)
    assert migration["old_identity"] == legacy["identity"]
    assert migration["new_identity"] == migrated["identity"]
    assert migration["last_generation"] == 1
    assert migrated["blocks"]==2 and legacy["unknown"]==5
    # H4 reopens the SAME migrated journal and continues, no synthetic confirmations.
    alias = root/"h4m.rcp"
    import os
    os.link(new,alias)
    rollback = collect(launch("h4","m",3,66),66,66)
    assert rollback["identity"]==migrated["identity"]
    status = json.loads(sp.check_output(cli+["status"],timeout=30))
    assert status["confirmed"]==66 and status["last_generation"]==3
    assert old.read_bytes()==frozen
    idx = root/"index.rwi"
    def build(path):
        start = time.perf_counter_ns()
        result = w.build(archive,path,"fixed",PIN)
        result.update(elapsed_ns=time.perf_counter_ns()-start)
        return result
    directory = build(idx)
    pin = directory["index_sha"]
    idx.write_bytes(idx.read_bytes()[:-1])
    def scoped(path,chunk,sha=pin):
        with w.Window(path,root/"probe.rcp","fixed",PIN,chunk,consumer="probe",
                      create=True,index=idx,index_sha=sha):
            pass
    reject(lambda:scoped(archive,0),"index_pin")
    with c.Continuous(*params,new) as full:
        assert full.confirmed==66
    rebuilt = build(root/"rebuilt.rwi")
    assert pin==rebuilt["index_sha"]
    idx = root/"rebuilt.rwi"
    reject(lambda:scoped(archive,0,"0"*64),"index_pin")
    damaged = root/"bad.rvr"
    damaged.write_bytes(raw[:-1])
    reject(lambda:scoped(damaged,0),"archive_size")
    damaged.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
    reject(lambda:c.Continuous(damaged,PIN,"fixed","m",new),"archive_digest")
    reject(lambda:scoped(damaged,63),"chunk_digest")
    scoped(damaged,0)
    # Stop the second launch before it can send any credit.
    from unittest.mock import patch
    exe = kit/("room-pull.exe" if sys.platform=="win32" else "room-pull")
    edge = root/"edge.rcp"
    with c.Continuous(archive,PIN,"fixed","edge",edge,create=True) as r:
        r.connect(os.path.relpath(exe),1)
        assert r._reader.exe == exe.resolve()
        for n in range(1,65):
            assert r.confirm(r.next()).sequence==n
        with patch("subprocess.Popen",side_effect=OSError("injected_start")):
            try:
                r.next()
            except OSError as exc:
                assert str(exc)=="injected_start"
            else:
                raise AssertionError("missing failure")
        assert r.status()["credit_B"]==64*24
    with c.Continuous(archive,PIN,"fixed","edge",edge) as r:
        assert r.confirmed==64 and r.receipt(65).state=="not_delivered"
        r.connect(exe,2)
        assert r.confirm(r.next()).sequence==65
    # The CLI should also resume from the same global cursor.
    cmd = PY+[str(ROOT/"tools"/"rove_continuous.py"),str(archive),PIN,"fixed","edge",
              str(edge),"read",str(exe),"3","--limit","1"]
    resumed = sp.check_output(cmd,timeout=30).splitlines()
    assert json.loads(resumed[0])["sample"]==rows[65]
    assert json.loads(resumed[1])["confirmed"]==66
    assert archive.read_bytes()==raw
    print(json.dumps(dict(platform=sys.platform,archive_sha=PIN,build=directory,rebuild=rebuilt,
                          migration=migration,boundary=["64 confirmed","65 not_delivered","65 recovered","66 CLI"],runs=results,rollback_confirmed=status["confirmed"])))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    kit = Path(sys.argv[1]).resolve()
    if len(sys.argv)>2:
        child(kit,Path(sys.argv[2]),*sys.argv[3:])
    else:
        with tempfile.TemporaryDirectory(dir="build/rcs") as folder:
            exercise(Path(folder),kit)
