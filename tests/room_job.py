# SPDX-License-Identifier: MIT
"""RAJ1 isolated real workers. Test barriers only exist in this driver."""
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess as sp
import sys
import tempfile
from threading import Timer

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/"tests")]
from observation_package import EXT, unpack
from room_hosted import PY, run
from room_kit import PIN
from tools import room_kit

WORKER = """
import sys
sys.path.insert(0,"examples")
import room_job as job
def gate(progress):
    job.emit(progress)
    if sys.stdin.buffer.readline()!=bytes((103,111,10)):
        raise EOFError
answer=job.run(sys.argv[1],sys.argv[2],int(sys.argv[3]),feedback=gate)
if sys.argv[4]=="drop":
    sys.exit(9)
job.emit(answer)
"""


def exercise(kit):
    def cli(*args,code=0):
        p = sp.run([*PY,"examples/room_job.py",*args],cwd=kit,capture_output=True,timeout=12)
        assert p.returncode==code,(p.stdout[:300],p.stderr[:300])
        return [json.loads(line) for line in p.stdout.splitlines()]

    def archive(*args):
        result = json.loads(run(*PY,"examples/room_cli.py","run","--history",*args,cwd=kit))
        return result["session"],result["history"]["pin"]

    source = archive("--change","20","8")
    cancelled = archive("--cancel-after","3")
    history = kit/"build/profile-history"
    def images():
        return {p:p.read_bytes() for p in history.rglob("*") if p.is_file()}
    saved = images()
    assert cli("start",*cancelled,"1",code=2)[0]["reason"]=="incomplete_pair"
    assert cli("start",source[0],"0"*64,"1",code=2)[0]["reason"]=="pin_mismatch"
    initial = cli("start",*source,"1")
    assert [r["done"] for r in initial[:-1]]==list(range(7))
    expected = dict(temperature=dict(unit="mC",minimum=20000,maximum=21000,total=123000,count=6),
                    humidity=dict(unit="m%RH",minimum=45000,maximum=45250,total=270750,count=6))
    assert initial[-1]["result"]==expected
    assert cli("cancel",*source,"1")[0]["state"]=="computed"
    assert cli("start",*source,"1",code=2)[0]["reason"]=="duplicate"

    @contextmanager
    def worker(key,drop=False):
        p=sp.Popen([*PY,"-c",WORKER,*source,str(key),"drop" if drop else "keep"],cwd=kit,
                   stdin=sp.PIPE,stdout=sp.PIPE)
        watchdog=Timer(30,p.kill)
        watchdog.start()
        try:
            yield p
        finally:
            watchdog.cancel()
            if p.poll() is None:
                p.kill()
            p.wait(timeout=5)
            p.stdin.close()
            p.stdout.close()

    def advance(p,n):
        for i in range(n+1):
            line=json.loads(p.stdout.readline())
            assert line["state"]=="progress" and line["done"]==i and "result" not in line
            if i<n:
                p.stdin.write(b"go\n")
                p.stdin.flush()

    with worker(2) as p:
        advance(p,2)
        assert cli("start",*source,"3",code=2)[0]["reason"]=="busy"
        assert cli("status",*source,"2")[0]["done"]==2
        pending=cli("cancel",*source,"2")[0]
        assert pending["state"]=="cancel_requested" and pending["outcome"]=="unknown"
        terminal=json.loads(p.communicate(b"go\n",timeout=5)[0])
        assert terminal["state"]=="cancelled" and terminal["done"]==2 and "result" not in terminal
    assert cli("status",*source,"2")[0]["outcome"]=="cancelled"

    for key,step in ((3,3),(4,6),(5,1)):
        with worker(key) as p:
            advance(p,step)
            if key==5:
                assert cli("cancel",*source,"5")[0]["state"]=="cancel_requested"
            p.kill()
            p.wait(timeout=5)
        check=cli("status",*source,str(key))[0]
        assert check["done"]==step and check["outcome"]=="unknown" and "result" not in check
        assert check["retry"] is False and cli("start",*source,str(key),code=2)[0]["reason"]=="duplicate"
    with worker(6,True) as p:
        advance(p,6)
        assert p.communicate(b"go\n",timeout=5)[0]==b"" and p.returncode==9
    recovered=cli("status",*source,"6")[0]
    assert recovered["result"]==expected and recovered["receipt"]=="unknown"
    assert cli("status",*source,"99",code=2)[0]["state"]=="unknown"
    other=archive()
    assert cli("status",*other,"1",code=2)[0]["reason"]=="unknown_job"
    assert cli("start",*other,"1")[-1]["session"]==other[0]
    sys.path.insert(0,str(kit/"examples"))
    import room_job as job
    assert Path(job.__file__).resolve()==kit/"examples/room_job.py"
    for key in range(7,16):
        assert job.run(*source,key)["result"]==expected
    assert cli("start",*source,"16",code=2)[0]["reason"]=="full"
    assert cli("status",*source,"1")[0]["result"]==expected
    db = job.DB
    before = db.read_bytes()
    assert cli("status",*source,"4")[0]["outcome"]=="unknown"
    assert db.read_bytes()==before and all(p.read_bytes()==b for p,b in saved.items())
    with sqlite3.connect(db) as con:
        con.execute("UPDATE jobs SET payload=? WHERE goal=6",(b"broken",))
    con.close()
    assert cli("status",*source,"6",code=2)[0]["reason"]=="damaged"
    print(json.dumps(dict(platform=sys.platform,schema="RAJ1",segments=6,sourceBytes=(history/source[0]/"room.rn1").stat().st_size,
          dbBytes=len(before),leaseBytes=job.LEASE.stat().st_size,retained=16,capacity="full",parallel="busy",
          cancelledAt=2,unknownAt=[3,6],cancelUnconfirmedAt=1,receiptAfterDrop="unknown",
          storedResult=expected,archive="unchanged",damaged="refused",retry=False),separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        folder=Path(tmp)
        kit=folder/"Room job"
        package=ROOT/"build"/("room-kit-"+room_kit.VERSION)/room_kit.NAME
        if not package.exists():
            package=room_kit.save(folder)
        unpack(package,PIN,kit)
        for name in ("room_stats.py","room_job.py"):
            shutil.copyfile(ROOT/"examples"/name,kit/"examples"/name)
        run("g++","-std=c++17","-O2","-Iinclude","examples/room_profile.cpp","-o","profile"+EXT,cwd=kit)
        exercise(kit)
