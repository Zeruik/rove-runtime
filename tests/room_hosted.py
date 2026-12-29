# SPDX-License-Identifier: MIT
"""Offline room/1 kit acceptance inside the separately checked out subject."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile

SUBJECT="7b6a8dab00571a9bbe56b6436775bd4867b7bbc1"
PREVIEW="a4b39f767a0b2b1243bb7770f445c675ea09f6c48dc1a4b4d6aa0e2891142367"
PRIOR="820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
ROOT=Path.cwd()
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
PY=[sys.executable,"-I","-B","-S"]


def run(*cmd,cwd=ROOT):
    return subprocess.run(cmd,cwd=cwd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                          check=True,timeout=120).stdout


def main():
    assert run("git","rev-parse","HEAD").decode().strip()==SUBJECT
    print("room/1 subject",SUBJECT,sys.platform,sys.version.split()[0],flush=True)
    print(run(*PY,"tools/audit.py","--committed").decode().strip(),flush=True)
    from tools.room_bundle import build
    from observation_package import unpack,compile_example,EXT
    directory=ROOT/"build"
    directory.mkdir(exist_ok=True)
    package=directory/"preview2.zip"
    data=build()
    assert sha256(data).hexdigest()==PREVIEW
    with package.open("xb") as f:
        f.write(data)
    kit=directory/"Room SDK"
    unpack(package,PREVIEW,kit)
    print("verified Preview 2",PREVIEW,flush=True)
    for c in json.loads((ROOT/"evidence/room-cli.cdx.json").read_bytes())["components"]:
        assert sha256((ROOT/c["name"]).read_bytes()).hexdigest()==c["hashes"][0]["content"]
    for name in ("include/rove/room_profile.hpp","examples/room_profile.cpp","examples/room_profile.py",
                 "examples/room_changes.py","examples/room_ledger.py","examples/room_cli.py","tests/room_cli.py"):
        assert not (kit/name).exists()
        shutil.copyfile(ROOT/name,kit/name)
    compiler=shutil.which("g++")
    print("compiler", "g++" if compiler else "runner MSVC via CMake",flush=True)
    for target,source in (("profile","room_profile"),("room","room_observe")):
        if compiler:
            run(compiler,"-std=c++17","-O2","-Iinclude","examples/"+source+".cpp","-o",target+EXT,cwd=kit)
        else:
            assert sys.platform=="win32"
            binary=compile_example(kit,target,source)
            shutil.copyfile(binary,kit/binary.name)
    legacy=run(*PY,"examples/room_observe.py",kit/("room"+EXT),kit/"prior.rn1",cwd=kit)
    assert sha256((kit/"prior.rn1").read_bytes()).hexdigest()==PRIOR
    assert [json.loads(x)["event"] for x in legacy.splitlines()]==["observation"]*3+["expired"]+["observation"]*2+["receipt"]
    print("original archive",PRIOR,flush=True)
    result=json.loads(run(*PY,"tests/room_cli.py","verify",cwd=kit))
    assert result["api"]=="room/1" and result["observations"]==result["oldReader"]==12
    assert result["storedBytes"][:2]==[0,0] and result["storedBytes"][2]>result["archiveBytes"]>0
    assert result["late"]==2 and result["cancelRestore"]=="refused" and result["restartPair"]==[20,8]
    print("accepted",json.dumps(result,separators=(",",":")),flush=True)
    guide=(ROOT/"docs/ROOM-CLI.md").read_text(encoding="utf8")
    fence=chr(96)*3
    snippet=guide.split(fence+"python")[1].split(fence)[0]
    (kit/"lesson.py").write_text(snippet,encoding="utf8")
    lines=run(sys.executable,"-B","-S","lesson.py",cwd=kit).splitlines()
    assert len(lines)==13 and lines[0]==b"configured" and sum(x.endswith(b" late") for x in lines)==2
    with ZipFile(package) as z:
        assert all((kit/n).read_bytes()==z.read(n) for n in z.namelist())
    print("guide and installed source unchanged PASS",SUBJECT)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    main()
