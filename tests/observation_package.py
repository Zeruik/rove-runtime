# SPDX-License-Identifier: MIT
"""Check two pinned local ZIPs through separate C++ builds and Python processes."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import zipfile

H5 = "fa42a2cdda1f7beab7709a47d1ce2ce67277b4342005b5687a03cff57f003f38"
V1 = "55f9820509c91dfe27dd14aa1ed3873bd2cb000157d22a8527f82d683d4cfebc"
PY = [sys.executable, "-I", "-B"]
EXT = ".exe" if sys.platform == "win32" else ""
ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def unpack(package, pin, target):
    assert digest(package) == pin
    with zipfile.ZipFile(package) as z:
        assert len(set(z.namelist())) == len(z.namelist())
        z.extractall(target)
    files = {p.relative_to(target).as_posix(): digest(p) for p in target.rglob("*") if p.is_file()}
    del files["SHA256SUMS"]
    manifest = {line[66:]: line[:64] for line in (target/"SHA256SUMS").read_text().splitlines()}
    assert manifest == files
    del files["SBOM.cdx.json"]
    sbom = json.loads((target/"SBOM.cdx.json").read_text(encoding="utf8"))
    assert files == {x["name"]: x["hashes"][0]["content"] for x in sbom["components"]}


def run(cmd, data=None, reject=False, cwd=None):
    res = sp.run(cmd, cwd=cwd, input=data, capture_output=True, timeout=60)
    if reject:
        assert res.returncode != 0
        return res
    if res.returncode:
        raise RuntimeError(res.stderr.decode(errors="replace")[:700])
    return res.stdout


def compile_example(root, target, source):
    if EXT and os.environ.get("GITHUB_ACTIONS") == "true":
        (root/"CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.16)\nproject(lesson LANGUAGES CXX)\n"
            "set(CMAKE_CXX_STANDARD 17)\ninclude_directories(include)\n"
            f"add_compile_options(/utf-8)\nadd_executable({target} examples/{source}.cpp)\n"
            f"target_link_libraries({target} PRIVATE psapi)\n", encoding="ascii")
        run(["cmake", "-S", ".", "-B", "native", "-A", "x64"], cwd=root)
        run(["cmake", "--build", "native", "--config", "Release", "--parallel", "1"], cwd=root)
        return root/"native"/"Release"/(target+EXT)
    flags = ["-Wall", "-Wextra", "-Werror"] if target == "room" else []
    libs = ["-lpsapi"] if EXT and target == "node" else []
    run(["g++", "-std=c++17", "-O2", *flags, "-Iinclude", f"examples/{source}.cpp",
         "-o", target+EXT, *libs], cwd=root)
    return root/(target+EXT)


def check(package, previous):
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as folder:
        work = Path(folder)
        old = work/"H5"
        unpack(previous, H5, old)
        node = compile_example(old, "node", "node")
        original = work/"old.rn1"
        run(PY+[old/"rove_sdk/rove_session.py", node, original])
        old_digest = digest(original)
        with tempfile.TemporaryDirectory(dir=work) as install:
            new = Path(install)/"本地 observation kit"
            unpack(package, V1, new)
            room = compile_example(new, "room", "room_observe")
            for bad in [b"RECORD RN1", b"RECORD RN1\0x\n", b"X"*40+b"\n"]:
                failed = run([room], bad, True)
                assert failed.returncode == 2 and b"STATE" not in failed.stdout
            assert b"STATE" not in run([room], b"LIST\n")
            contract = json.loads(run(PY+[new/"tests/room_contract.py", room]))
            assert (contract["temperature"], contract["humidity"], contract["expired"],
                    contract["archived"], contract["historical"]) == (5, 3, 1, 9, 5)
            assert contract["slow_first"] == "timeout" and contract["slow_unknown"] == 1
            assert contract["slow_entered"] == [1]
            lesson = work/"lesson.rn1"
            cmd = PY+[new/"examples/room_observe.py", room, lesson]
            rows = [json.loads(line) for line in run(cmd).splitlines()]
            assert [r["event"] for r in rows] == ["observation"]*3+["expired"]+["observation"]*2+["receipt"]
            current = digest(lesson)
            assert b"Archive exists" in run(cmd, reject=True).stderr and digest(lesson) == current
            code = ("import sys,json;sys.path.insert(0,sys.argv[1]);import rove_observation as sdk;"
                    "print(json.dumps(sdk.history(sys.argv[2])))")
            legacy = PY+[old/"rove_sdk/rove_node.py", "--history"]
            for archive, n in [(original, 96), (lesson, 9)]:
                v1 = json.loads(run(PY+["-c", code, new, archive]))
                h5 = [json.loads(line) for line in run(legacy, archive.read_bytes()).splitlines()]
                assert v1 == h5 and len(v1) == n and all(e["event"] == "history" for e in v1)
            broken = work/"truncated"
            broken.write_bytes(lesson.read_bytes()[:-4])
            assert not run(PY+["-c", code, new, broken], reject=True).stdout
            run(legacy, broken.read_bytes(), reject=True)
        assert not new.exists() and digest(lesson) == current and digest(original) == old_digest
        assert len(run(legacy, lesson.read_bytes()).splitlines()) == 9
        print(json.dumps(dict(platform=sys.platform, package=V1, old=H5, old_rows=96,
                              new_rows=9, old_archive=old_digest, new_archive=current,
                              malformed_grants=3, retained=True, contract=contract)))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    check(Path(sys.argv[1]), Path(sys.argv[2]))
