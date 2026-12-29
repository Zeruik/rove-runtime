# SPDX-License-Identifier: MIT
"""One serialized short and complete scan, same H4 peer. No network."""
from pathlib import Path
import json
import os
import subprocess as sp
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"tools"),str(ROOT/"tests")]
from window import fixture, PIN, PY
from rove_session import peak
from rove_continuous import Continuous, binding

clock = time.perf_counter_ns


def scan(kit, root, mode, limit):
    sys.path.insert(0,str(kit))
    import rove_sdk
    assert Path(rove_sdk.__file__).resolve().parent==kit/"rove_sdk"
    exe = kit/("room-pull.exe" if os.name=="nt" else "room-pull")
    archive = root/"fixed.rvr"
    journal = root/(mode+str(limit)+".rcp")
    label = binding("fixed","scan")
    timers = dict(journal_ns=0,opens_ns=0,peers=0,child_cpu_ns=0)
    if os.name=="nt":
        import ctypes as ct
        class TimedPeer(sp.Popen):
            measured = False
            def wait(self,*args,**kw):
                result = super().wait(*args,**kw)
                if not self.measured:
                    fields = [ct.c_ulonglong() for _ in range(4)]
                    ok = ct.windll.kernel32.GetProcessTimes(ct.c_void_p(int(self._handle)),
                                                           *(ct.byref(f) for f in fields))
                    if not ok:
                        raise OSError("child times")
                    timers["child_cpu_ns"] += (fields[2].value+fields[3].value)*100
                    self.measured = True
                return result
        sp.Popen = TimedPeer
    else:
        import resource
    def timed(fn, field):
        def wrapper(*a,**kw):
            t = clock()
            answer = fn(*a,**kw)
            timers[field] += clock()-t
            if field=="opens_ns":
                timers["peers"] += 1
            return answer
        return wrapper
    begin = clock()
    if mode=="h4":
        reader = rove_sdk.Snapshot.open(archive,PIN).progress(label,journal,create=True)
        options = dict(snapshot=True)
    else:
        reader = Continuous(archive,PIN,"fixed","scan",journal,create=True)
        options = {}
    setup = clock()-begin
    with reader as r:
        r._append = timed(r._append,"journal_ns")
        if mode=="h4":
            r._reader.connect = timed(r._reader.connect,"opens_ns")
        else:
            r._reader._open = timed(r._reader._open,"opens_ns")
        r.connect(exe,1,**options)
        ready = clock()-begin
        for n in range(1,limit+1):
            item = r.next()
            v = item.sample
            assert (v.sequence,v.capture_ns,v.celsius,v.variance)==(n,n*10000000,20+(n%20)/10,0.0)
            assert r.confirm(item).sequence==n
        if limit==4096:
            assert r.next() is None
        state = r.status()
        assert state["confirmed"]==limit and state["unknown"] is None
        state["logical_B"] = sum(v for k,v in state.items() if k.endswith("_B") and k!="logical_B")
    duration = clock()-begin
    if os.name!="nt":
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        timers["child_cpu_ns"] = round((usage.ru_utime+usage.ru_stime)*1e9)
    assert timers["peers"]==(1 if mode=="h4" else (limit+63)//64)
    assert state["journal_written_B"]==journal.stat().st_size
    print(json.dumps(dict(mode=mode,setup_ns=setup,ready_ns=ready,reader_ns=duration,
                          reader_peak_B=peak(),reader_cpu_ns=time.process_time_ns(),**timers,**state)))


def main(kit,out):
    with tempfile.TemporaryDirectory(dir="build/scan") as folder:
        archive = Path(folder)/"fixed.rvr"
        archive.write_bytes(fixture())
        with out.open("x",encoding="utf8",newline="\n") as stream:
            for size,mode in [(8,"h4"),(8,"bounded"),(4096,"bounded"),(4096,"h4")]:
                begin = clock()
                data = sp.check_output(PY+[__file__,str(kit),folder,mode,str(size)],timeout=360)
                elapsed = clock()-begin
                row = json.loads(data)
                row.update(wall_ns=elapsed,report_B=len(data),platform=sys.platform)
                print(json.dumps(row),file=stream,flush=True)
                print(sys.platform,size,mode,row["logical_B"],elapsed,flush=True)
                assert archive.read_bytes()==fixture()


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    kit = Path(sys.argv[1]).resolve()
    if len(sys.argv)==3:
        main(kit,Path(sys.argv[2]))
    else:
        scan(kit,Path(sys.argv[2]),sys.argv[3],int(sys.argv[4]))
