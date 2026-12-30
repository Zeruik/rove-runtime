# SPDX-License-Identifier: MIT
"""Release gate on extracted kits with no overlay from the development tree."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from observation_package import unpack,EXT
from room_hosted import PY,PREVIEW,PRIOR,run
from room_kit import PIN
from tools import room_suite,room_bundle,room_kit,audit
import runpy

SUITE="7d6caf9050decc10f4261d69e0f73ecd82372f3483b9d5f84a7a0e4a529b6237"


def verify(work,package):
    new,prior,obs=[work/name for name in ("Room 2","Room 1","Observation 2")]
    unpack(package,SUITE,new)
    for blob,digest,folder in [(room_kit.build(),PIN,prior),(room_bundle.build(),PREVIEW,obs)]:
        source=folder.with_suffix(".zip")
        source.write_bytes(blob)
        unpack(source,digest,folder)
    # Exercise the public tutorial in its own clean extraction, including the rollback.
    print("RoomTrial", run(*PY,"tools/room_trial.py",prior.with_suffix(".zip"),package).decode().strip(),
          flush=True)
    with ZipFile(package) as z:
        for name in z.namelist():
            audit.check_text(name,z.read(name).decode("utf8"))
    assert (new/"VERSION").read_text().strip()==room_suite.VERSION
    sbom=json.loads((new/"SBOM.cdx.json").read_bytes())
    assert sbom["metadata"]["component"]["version"]==room_suite.VERSION
    for folder in (new,prior):
        run("g++","-std=c++17","-O2","-Iinclude","examples/room_profile.cpp","-o","profile"+EXT,cwd=folder)
    runpy.run_path(str(ROOT/"tests/room_app.py"))["check"](new)
    assert Path(sys.modules["room_app"].__file__).resolve()==(new/"examples/room_app.py").resolve()
    def cli(folder,*args):
        return json.loads(run(*PY,"examples/room_flow.py" if folder==new else "examples/room_cli.py",
                              *args,cwd=folder))
    assert json.loads(run(*PY,"tools/room_csv.py","describe",cwd=new))["builtin"]
    guide=(new/"README.md").read_text(encoding="utf8").split("```python")[1].split("```")[0]
    lesson=new/"check_table.py"
    lesson.write_text(guide+"\nimport sys\nsys.stdout.buffer.write(roundtrip(sys.stdin.buffer.read(),sys.argv[1]))\n")
    def binary(folder,cmd,raw):
        return subprocess.check_output(cmd,cwd=folder,input=raw,timeout=30)
    def exchange(src,dst):
        result=cli(src,"run","--history","--change","20","9")
        sid,pin=result["session"],result["history"]["pin"]
        path=src/"build/profile-history"/sid
        saved={p.name:p.read_bytes() for p in path.iterdir()}
        dest=dst/"build/profile-history"/sid
        shutil.copytree(path,dest)
        for folder in (dst,src):
            state=cli(folder,"inspect",sid,"--pin",pin)
            assert state["samples"]==12 and state["values"]==[20,9] and state["current"] is False
        answer=cli(new,"stats",sid,pin,"temperature")
        assert answer["status"]=="result" and answer["stats"]["count"]==6
        raw=saved["room.rn1"]
        digest=sha256(raw).hexdigest()
        csv=binary(new,[sys.executable,"-B","-S",lesson.name,digest],raw)
        restored=binary(new,[*PY,"tools/room_csv.py","room-csv/1","restore",digest,"unit","clock"],csv)
        assert restored==raw
        reader="""import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from rove_observation.rove_node import history
print(len(list(history(sys.stdin.buffer))))
"""
        assert binary(obs,[*PY,"-c",reader],restored).strip()==b"12"
        for folder in (path,dest):
            assert saved=={p.name:p.read_bytes() for p in folder.iterdir()}
        return [len(raw),len(csv),digest]
    forward=exchange(prior,new)
    back=exchange(new,prior)
    assert forward==back
    run("g++","-std=c++17","-O2","-Iinclude","examples/room_observe.cpp","-o","room"+EXT,cwd=obs)
    run(*PY,"examples/room_observe.py",obs/("room"+EXT),obs/"prior.rn1",cwd=obs)
    raw=(obs/"prior.rn1").read_bytes()
    assert sha256(raw).hexdigest()==PRIOR
    csv=binary(new,[sys.executable,"-B","-S",lesson.name,PRIOR],raw)
    assert len(csv)==1439 and raw==(obs/"prior.rn1").read_bytes()
    bad=subprocess.run([*PY,"tools/room_csv.py","preview","room-csv/1","restore",PRIOR,"processing"],
                       cwd=new,input=csv,capture_output=True,timeout=15)
    assert bad.returncode==2 and json.loads(bad.stdout)["error"]=="unknown_only_processing"
    with ZipFile(package) as z:
        assert all((new/n).read_bytes()==z.read(n) for n in z.namelist())
    print("Suite",json.dumps(dict(platform=sys.platform,version=room_suite.VERSION,sha256=SUITE,
          bytes=package.stat().st_size,legacy=PRIOR,roundtrip=forward,rollback=True,
          oldReader=12,oldArchive=9,receiptRequired="refused",originals="unchanged")),flush=True)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    directory=ROOT/"build"/("room-kit-"+room_suite.VERSION)
    package=directory/room_suite.NAME
    if not package.exists():
        package=room_suite.save(directory)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        verify(Path(tmp),package)
