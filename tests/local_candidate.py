# SPDX-License-Identifier: MIT
"""Extract and exercise only the locally built, explicitly pinned candidate."""
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from sdk_reconnect import fixture


def sha(data):
    return hashlib.sha256(data).hexdigest()


def test(package, pin, kit, work):
    assert sha(package.read_bytes())==pin
    with zipfile.ZipFile(package) as z:
        names = set(z.namelist())
        assert len(names)==len(z.namelist())
        checks = dict(line.split("  ",1)[::-1] for line in z.read("SHA256SUMS").decode().splitlines())
        assert names==set(checks)|{"SHA256SUMS"}
        for name,digest in checks.items():
            assert sha(z.read(name))==digest
        sbom = json.loads(z.read("SBOM.cdx.json"))
        assert {i["name"]:i["hashes"][0]["content"] for i in sbom["components"]} == {
            n:h for n,h in checks.items() if n!="SBOM.cdx.json"}
        assert not any("lease" in n or "supervis" in n or n.endswith((".exe",".dll",".so")) for n in names)
        z.extractall(kit)
    ext = ".exe" if os.name=="nt" else ""
    if ext and os.environ.get("GITHUB_ACTIONS")=="true":
        import shutil
        (kit/"CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.16)\nproject(kit LANGUAGES CXX)\n"
            "set(CMAKE_CXX_STANDARD 17)\ninclude_directories(include)\n"
            "add_compile_options(/utf-8)\nadd_executable(room-pull examples/pull.cpp)\n"
            "add_executable(node examples/node.cpp)\ntarget_link_libraries(node PRIVATE psapi)\n",
            encoding="ascii")
        for args in (["-S",".","-B","native","-A","x64"],
                     ["--build","native","--config","Release","--parallel","1"]):
            sp.run(["cmake",*args],cwd=kit,check=True,timeout=120,stdout=sys.stderr)
        for name in ("node.exe","room-pull.exe"):
            shutil.copyfile(kit/"native"/"Release"/name,kit/name)
    else:
        for src, name in [("node","node"),("pull","room-pull")]:
            libs = ["-lpsapi"] if ext and src=="node" else []
            sp.run(["g++","-std=c++17","-O2","-Iinclude",f"examples/{src}.cpp","-o",name+ext]+libs,
                   cwd=kit,check=True,timeout=150)
    return exercise(kit,work,pin)


def exercise(kit,work,pin):
    ext = ".exe" if os.name=="nt" else ""
    exe = kit/("room-pull"+ext)
    def run(*args,data=None,ok=True):
        result = sp.run([sys.executable,"-I","-B",kit/"run.py",*args],cwd=work,input=data,
                        capture_output=True,timeout=30)
        assert (result.returncode==0)==ok,result.stderr
        return [json.loads(line) for line in result.stdout.splitlines()]
    for assisted in [False,True]:
        path = work/("opt.rn1" if assisted else "default.rn1")
        rows = run("lab",kit/("node"+ext),path,*(["--assist"] if assisted else []))
        assert rows[-1]["state"]=="complete" and rows[-1]["counts"]==[60,30,6]
        assert sum(r["event"]=="measurement" for r in rows)==90
        assert sum(r["event"]=="correction" for r in rows)==(55 if assisted else 0)
        assert any(r["event"]=="hint" for r in rows)==assisted
    raw = path.read_bytes()
    assert raw==(work/"default.rn1").read_bytes()
    replay = run("timeline","--history",data=raw)
    assert len(replay)==96 and all(r["event"]=="history" for r in replay)
    run("timeline","--history",data=raw[:-1],ok=False)
    demo = run("h4","demo",exe,"room")[0]
    assert run("h4","inspect","room/room.rvr","--sha256",demo["sha256"])[0]["count"]==20
    source = work/"fixed.rvr"
    source.write_bytes(fixture())
    digest = sha(source.read_bytes())
    base = ["history",source,digest,"fixed","alice","a.rcp"]
    for gen,extra,first,last in [(1,["--create"],1,65),(2,["--whole"],66,129),(3,[],130,131)]:
        rows = run(*base,"read",exe,str(gen),"--limit",str(last-first+1),*extra)
        assert [i["sample"]["sequence"] for i in rows[:-1]]==list(range(first,last+1))
        assert rows[-1]["confirmed"]==last and rows[-1]["scope"]=="full"
        assert rows[-1]["transfer"]==("whole" if gen==2 else "bounded")
    status = run(*base,"status")[0]
    assert status["confirmed"]==131 and status["transfer"] is None
    window = ["window",source,digest,"fixed"]
    idx = run(*window,"build","index.rwi")[0]["index_sha"]
    rows = run(*window,"read",exe,"b.rcp","1","1","--consumer","bob","--create","--limit","1",
               "--window","index.rwi",idx)
    assert rows[0]["sample"]["sequence"]==65 and rows[-1]["scope"]=="window"
    assert source.read_bytes()==fixture()
    sys.path.insert(0,str(kit))
    import rove_sdk as api
    assert Path(api.__file__).resolve().parent==kit/"rove_sdk"
    assert api.lab().intents[1].predict is None
    with api.Continuous(source,digest,"fixed","carol",work/"c.rcp",create=True,whole=True) as r:
        r.connect(exe,1)
        assert r.confirm(r.next()).sequence==1
    return dict(platform=sys.platform,sha256=pin,rn1=96,timely=90,h4=20,window=65,
                confirmed=[65,129,131],api_confirmed=1)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir="build/scan") as d:
        root = Path(d).resolve()
        print(json.dumps(test(Path(sys.argv[1]),sys.argv[2],root/"开发 SDK",root)))
