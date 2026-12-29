# SPDX-License-Identifier: MIT
"""Verify a fresh two-source walkthrough, its report and independent cold reads."""
import json
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from observation_package import unpack,EXT
from room_hosted import PY,run
from room_kit import PIN
from tools import room_kit


def check(kit):
    def app(*args):
        p=sp.run([*PY,"examples/room_app.py",*args],cwd=kit,input=b"",capture_output=True,timeout=90)
        assert p.returncode==0,(p.stdout[:250],p.stderr[-250:])
        return p.stdout.decode("utf-8"),p.stderr.decode()
    history=kit/"build/profile-history"
    db=kit/"build/room-jobs/jobs.sqlite"
    plain,err=app()
    assert not err and "未使用" in plain and "观测" in plain
    assert not history.exists() and not db.parent.exists()
    text,err=app("--history","--json")
    previous=json.loads(text)["rooms"]
    assert not err and not db.parent.exists()
    saved={p:p.read_bytes() for p in history.rglob("*") if p.is_file()}
    text,err=app("--history","--jobs","--json")
    data=json.loads(text)
    rooms=data["rooms"]
    assert data["leaseMs"]==5000 and not data["prediction"] and not data["retry"]
    assert len({r["session"] for group in (rooms,previous) for r in group.values()})==4
    assert rooms["A"]["view"]["owner"]!=rooms["B"]["view"]["owner"]
    assert rooms["A"]["view"]["nodes"]["stats"]["session"]!=rooms["B"]["view"]["nodes"]["stats"]["session"]
    assert rooms["A"]["expiredRequest"]=="expired"
    assert rooms["A"]["afterWithdrawal"]=="dependency_unknown"
    assert rooms["B"]["afterWithdrawal"]=="answered" and rooms["B"]["survivingTotal"]==123000
    raw=[]
    database=db.read_bytes()
    for name,room in rooms.items():
        sid,pin=room["session"],room["pin"]
        assert room["first"]["session"]==sid and room["first"]["status"]=="active"
        assert room["first"]["version"]=="RNP1" and room["serviceAfterExit"]=="withdrawn"
        assert room["count"]==12 and room["late"]==(12 if name=="A" else 0)
        assert room["stats"]==previous[name]["stats"]
        graph=room["view"]
        assert graph["schema"]=="RLD1" and graph["edges"][0]["session"]==sid
        assert graph["nodes"]["archive"]["pin"]==pin and graph["nodes"]["room"]["status"]=="withdrawn"
        assert graph["nodes"]["stats"]["version"]=="RQS1"
        raw.append((history/sid/"room.rn1").read_bytes())
        assert len(raw[-1].splitlines())==14
        assert f"lookup {name} status {sid} {pin} 1" in err
        job=room["job"]
        assert job["version"]=="RAJ1" and job["receipt"]=="unknown"
        assert job["progress"]==list(range(7 if name=="A" else 3))
        assert err.count("progress "+name+" ")==len(job["progress"])
        status=json.loads(run(*PY,"examples/room_flow.py","status",sid,pin,"1",cwd=kit))
        assert status["outcome"]==job["reopened"]==("computed" if name=="A" else "cancelled")
        assert ("result" in status)==(name=="A")
        for field,total in (("humidity",270750),("temperature",123000)):
            stats=room["stats"][field]
            assert stats["total"]==total and stats["count"]==6 and stats["late"]==room["late"]//2
            if name=="A":
                assert status["result"][field]["total"]==total
    assert raw[0]==raw[1] and all(p.read_bytes()==v for p,v in saved.items())
    assert database==db.read_bytes() and data["kitDatabaseBytes"]==len(database)
    sys.path.insert(0,str(kit/"examples"))
    import room_app
    report=room_app.render(data)
    assert all(s in report for s in ["dependency_unknown","computed","cancelled","unknown","expired","未验证"])
    print(json.dumps(dict(platform=sys.platform,ordinary=24,ordinaryFiles=0,serviceOnlyJobFiles=0,
          sourceBytes=[r["sourceBytes"] for r in rooms.values()],sameRN1=len(raw[0]),late=[12,0],
          afterWithdrawal=["dependency_unknown","answered"],ttl="expired",goals=["computed","cancelled"],
          progress=[7,3],receipt="unknown",dbBytes=len(database),priorUnchanged=True),separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        folder=Path(tmp)
        kit=folder/"Room application"
        package=ROOT/"build"/("room-kit-"+room_kit.VERSION)/room_kit.NAME
        if not package.exists():
            package=room_kit.save(folder)
        unpack(package,PIN,kit)
        for name in ("room_stats.py","room_job.py","room_flow.py","room_directory.py","room_app.py"):
            shutil.copyfile(ROOT/"examples"/name,kit/"examples"/name)
        run("g++","-std=c++17","-O2","-Iinclude","examples/room_profile.cpp","-o","profile"+EXT,cwd=kit)
        check(kit)
