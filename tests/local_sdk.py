# SPDX-License-Identifier: MIT
"""Verify and exercise a locally built H4 source ZIP, using fresh directories."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess as sp
import sys
import time
import zipfile

ROOM = "abbd2a6d188edf4625963577ebfe143bf909eb8637e196ba0e2ad3743b17cb21"
LESSON = "5eec10e9e0a44c155dafd8523025a9a6a8d7ac167755bc901681a09db1789fb6"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main(bundle, lesson, target):
    target.mkdir()
    kit = target/"独立 SDK"
    kit.mkdir()
    with zipfile.ZipFile(bundle) as z:
        names=z.namelist()
        assert len(names)==len(set(names))==17
        hashes=dict(line.split("  ",1)[::-1] for line in z.read("SHA256SUMS").decode().splitlines())
        assert set(hashes)==set(names)-{"SHA256SUMS"}
        for name,h in hashes.items():
            assert sha(z.read(name))==h and (kit/name).resolve().is_relative_to(kit)
        sbom=json.loads(z.read("SBOM.cdx.json"))
        assert {c["name"]:c["hashes"][0]["content"] for c in sbom["components"]}=={
            k:v for k,v in hashes.items() if k!="SBOM.cdx.json"}
        z.extractall(kit)
    exe=kit/("room-pull.exe" if os.name=="nt" else "room-pull")
    if os.name=="nt" and os.environ.get("GITHUB_ACTIONS")=="true":
        # Native Visual Studio runner. Build only the unpacked source.
        (kit/"CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.16)\nproject(room LANGUAGES CXX)\n"
            "add_executable(room-pull examples/pull.cpp)\n"
            "target_include_directories(room-pull PRIVATE include)\n"
            "target_compile_features(room-pull PRIVATE cxx_std_17)\n"
            "target_compile_options(room-pull PRIVATE /utf-8)\n", encoding="ascii")
        for args in (["-S",".","-B","native","-A","x64"],
                     ["--build","native","--config","Release","--parallel","1"]):
            sp.run(["cmake",*args],cwd=kit,check=True,timeout=120,stdout=sys.stderr)
        exe=kit/"native"/"Release"/"room-pull.exe"
    else:
        sp.run(["g++","-std=c++17","-O1","-Wall","-Wextra","-Werror","-Iinclude",
                "examples/pull.cpp","-o",exe.name],cwd=kit,check=True,timeout=120)
    info=dict(platform=sys.platform,python=sys.version.split()[0],kit_sha256=sha(bundle.read_bytes()),
              kit_bytes=bundle.stat().st_size,runs=[])
    def run(label,*args,error=None):
        start=time.perf_counter_ns()
        p=sp.run([sys.executable,"-I","-B",str(kit/"run.py"),*map(str,args)],
                 cwd=target,capture_output=True,timeout=20)
        elapsed=time.perf_counter_ns()-start
        row=dict(name=label,wall_ns=elapsed,stdout_B=len(p.stdout),stderr_B=len(p.stderr))
        info["runs"].append(row)
        if error:
            assert p.returncode==2 and not p.stdout and json.loads(p.stderr)["error"]==error,p.stderr
            row["error"]=error
            return
        assert p.returncode==0 and not p.stderr,p.stderr
        result=[json.loads(s) for s in p.stdout.splitlines()]
        assert all(x["schema"]=="rove-sdk/H4" for x in result)
        row["last"]=result[-1]
        return result
    def consume(label,source,expected,journal,generation,first,last,*args):
        rows=run(label,"consume",source,"--sha256",expected,"--source","lab",
                 "--journal",journal,"--generation",generation,"--producer",exe,*args)
        raw=(target/source).read_bytes()
        assert sha(raw)==expected
        assert len(rows)==2*(last-first+1)+1
        for i in range(first,last+1):
            a,b=rows[2*(i-first):2*(i-first)+2]
            s=a["sample"]
            assert (s["sequence"],s["capture_ns"],s["celsius"],s["variance"])==struct.unpack_from(
                "<QQdd",raw,16+48*(i-1)+12)
            assert a["key"]==b["receipt"]["key"] and b["receipt"]["state"]=="confirmed"
        progress=rows[-1]["progress"]
        assert progress["confirmed"]==last and progress["snapshot_B"]==len(raw)
        assert progress["echo_B"]==len(raw)+4 and progress["credit_B"]==24*(last-first+1)
        assert progress["reply_B"]==72*(last-first+1)
        return rows[-1]["logical_B"]
    assert run("default","demo",exe,"room")[0]["sha256"]==ROOM
    assert [p.name for p in (target/"room").iterdir()]==["room.rvr"]
    raw=(target/"room/room.rvr").read_bytes()
    assert sp.check_output([exe,"archive"],timeout=5)==raw
    assert run("inspect","inspect","room/room.rvr","--sha256",ROOM)[0]["count"]==20
    info["normal_B"]=consume("all","room/room.rvr",ROOM,"a.rcp",1,1,20,"--create")
    first=consume("stop","room/room.rvr",ROOM,"b.rcp",1,1,7,"--create","--limit",7)
    before=(target/"b.rcp").read_bytes()
    run("digest","consume","room/room.rvr","--sha256",LESSON,"--source","lab",
        "--journal","b.rcp","--producer",exe,"--generation",2,error="archive_digest")
    assert (target/"b.rcp").read_bytes()==before
    info["resume_B"]=first+consume("resume","room/room.rvr",ROOM,"b.rcp",2,8,20)
    assert sha(lesson.read_bytes())==LESSON
    info["legacy_B"]=consume("lesson",lesson,LESSON,"old.rcp",1,1,30,"--create")
    run("history_fixture","demo",exe,"room-history","--policy","gap")
    args=["history","room-history/room.rvr","--sha256",ROOM,"--generation",1,
          "--events","room-history/events.rdn","--copies","room-history/copies.rvf","--at-ns"]
    run("denied",*args,800000000,error="hint_grant")
    for ms,kind in ((308,"invalidate"),(800,"hint"),(808,"correction"),(1908,"cancelled")):
        v=run(kind,*args,ms*1000000,"--allow-hints")[0]
        if kind=="hint":
            assert v["hint"]["value"]==21 and v["copy"]["sequence"]==6
        elif kind=="cancelled":
            assert v["state"]==kind and v["copy"] is v["hint"] is None
        else:
            assert v["settlements"][0]["kind"]==kind and v["hint"] is None
            if kind=="correction":
                assert v["settlements"][0]["value"]==2 and v["copy"]["celsius"]==23
    damaged=target/"damaged.rdn"
    damaged.write_bytes((target/"room-history/events.rdn").read_bytes()[:-1])
    args[args.index("--events")+1]=damaged
    run("torn",*args,808000000,"--allow-hints",error="control_size")
    info["isolated_B"]=consume("after_error","room-history/room.rvr",ROOM,"c.rcp",1,1,20,"--create")
    assert info["normal_B"]==info["isolated_B"] and sha(lesson.read_bytes())==LESSON
    for data in (raw[:-1],raw[:-1]+bytes([raw[-1]^1])):
        p=sp.run([exe,"snapshot","1","0"],input=data,capture_output=True,timeout=10)
        assert p.returncode==2 and not p.stdout
    print(json.dumps(info,separators=(",",":")))


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit("local_sdk.py trusted-kit.zip lesson.rvr new-directory")
    main(*(Path(v).resolve() for v in sys.argv[1:]))
