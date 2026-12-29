# SPDX-License-Identifier: MIT
"""Separate installations of the room supplement and the original Preview 2."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from room_hosted import run, PREVIEW, PRIOR, PY
from observation_package import unpack, EXT
from tools import audit, room_bundle, room_kit

PIN="b23eda10a6108e917846e5d5b4b0082ee97d9f883b23d15068465ab31920337a"


def check(work):
    old,kit=work/"Original SDK",work/"Room SDK"
    package=room_kit.save(work/"delivery")
    unpack(package,PIN,kit)
    assert (kit/"VERSION").read_text().strip()==room_kit.VERSION
    with ZipFile(package) as z:
        for key in z.namelist():
            audit.check_text(key,z.read(key).decode())
    original=ROOT/"build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip"
    if not original.exists():
        original=work/"original.zip"
        original.write_bytes(room_bundle.build())
    unpack(original,PREVIEW,old)
    for p in (old/"rove_observation/rove_node.py",old/"include/rove/runtime.hpp",
              old/"include/rove/wire.hpp",old/"include/rove/local_graph.hpp"):
        assert p.read_bytes()==(kit/p.relative_to(old)).read_bytes()
    for folder,source,target in ((kit,"room_profile","profile"),(old,"room_observe","room")):
        run("g++","-std=c++17","-O2","-Iinclude","examples/"+source+".cpp","-o",target+EXT,cwd=folder)
    result=json.loads(run(*PY,"tests/room_cli.py","verify",cwd=kit))
    assert result["api"]=="room/1" and result["observations"]==12 and result["late"]==2
    assert result["storedBytes"]==[0,0,7466] and result["archiveBytes"]==517
    assert result["restartPair"]==[20,8] and result["cancelRestore"]=="refused"
    print("accepted",json.dumps(result,separators=(",",":")),flush=True)
    guide=(kit/"README.md").read_text(encoding="utf8")
    fence=chr(96)*3
    snippet=guide.split(fence+"python")[1].split(fence)[0]
    (kit/"lesson.py").write_text(snippet,encoding="utf8")
    lines=run(sys.executable,"-B","-S","lesson.py",cwd=kit).splitlines()
    assert len(lines)==13 and lines[0]==b"configured" and sum(x.endswith(b" late") for x in lines)==2
    record=max((kit/"build/profile-history").glob("*/room.rn1"),key=lambda p:p.stat().st_size)
    saved=record.read_bytes()
    code="""import sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from rove_observation import rove_node as rn
rows=list(rn.history(Path(sys.argv[1]).read_bytes().splitlines(True)))
assert len(rows)==12 and all(r['event']=='history' for r in rows)
assert [r['kind'] for r in rows]==[1,2]*6
assert [r['seq'] for r in rows]==[i for i in range(1,7) for _ in range(2)]
"""
    run(*PY,"-c",code,record,cwd=old)
    legacy=run(*PY,"examples/room_observe.py",old/("room"+EXT),old/"prior.rn1",cwd=old)
    assert sha256((old/"prior.rn1").read_bytes()).hexdigest()==PRIOR
    assert [json.loads(x)["event"] for x in legacy.splitlines()]==["observation"]*3+["expired"]+["observation"]*2+["receipt"]
    from room_csv_check import verify
    verify(old,old/"prior.rn1")
    verify(old,record)
    assert saved==record.read_bytes()
    for folder,archive in ((kit,package),(old,original)):
        with ZipFile(archive) as z:
            assert all((folder/n).read_bytes()==z.read(n) for n in z.namelist())
    print("PASS standalone guide, Preview 2 history 12 and prior",PRIOR,flush=True)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if os.environ.get("GITHUB_ACTIONS")=="true":
        assert run("git","rev-parse","HEAD").decode().strip()==os.environ["GITHUB_SHA"]
        print("subject",os.environ["GITHUB_SHA"],flush=True)
        print(run(*PY,"tools/audit.py","--committed").decode().strip(),flush=True)
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as directory:
        check(Path(directory))
