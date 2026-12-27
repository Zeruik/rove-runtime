#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""One-command local build for GCC/MinGW. No package manager or global install."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
WIN = os.name == "nt"
EXT = ".exe" if WIN else ""


def run(command, **kw):
    print("+", Path(command[0]).name, *(str(x) for x in command[1:]), flush=True)
    return subprocess.run(command, cwd=ROOT, check=True, **kw)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=Path("build") / ("windows" if WIN else "linux-native"))
    p.add_argument("--test", action="store_true", help="also build and run native, SDK and CLI tests")
    p.add_argument("--cxx", default="g++", help="trusted C++17 compiler, GCC-compatible")
    a = p.parse_args()
    out = (ROOT / a.out).resolve()
    if not out.is_relative_to(ROOT/"build") or out == ROOT/"build":
        p.error("choose a subdirectory of build/")
    out.mkdir(parents=True,exist_ok=True)
    tmp = out / "tmp"
    tmp.mkdir(exist_ok=True)
    os.environ.update(TMPDIR=str(tmp),TEMP=str(tmp),TMP=str(tmp),PYTHONDONTWRITEBYTECODE="1")
    cxx = shutil.which(a.cxx)
    if not cxx:
        p.error("GCC not found. Choose a trusted compiler with --cxx.")
    version = (ROOT/"VERSION").read_text().strip()
    flags = ["-std=c++17","-O2","-ffp-contract=off","-Wall","-Wextra","-Wpedantic",
             "-Werror","-Iinclude","-s"]
    links = []
    if WIN:
        windres = Path(cxx).with_name("windres.exe")
        if not windres.is_file():
            p.error("MinGW windres.exe must be installed next to g++")
        obj = out / "rove-resource.o"
        run([windres,"-I.","-i","brand/rove.rc","-O","coff","-o",obj])
        flags.extend(["-static","-Wl,--no-insert-timestamp"])
        links = [obj,"-municode","-lpsapi"]
    exe = out / ("rove-runtime"+EXT)
    run([cxx,*flags,"src/main.cpp",*links,"-o",exe])
    if subprocess.check_output([exe,"version"],text=True,timeout=10).strip() != version:
        raise RuntimeError("version mismatch")
    run([exe,"about"],timeout=10)
    if a.test:
        for name,source in (("room","examples/room.cpp"),("rove-tests","tests/runtime.cpp")):
            target = out / (name+EXT)
            run([cxx,*flags,source,"-o",target])
            run([target],timeout=30)
        for script in ("conformance.py","adapters.py","faults.py"):
            run([sys.executable,"-I","-B",ROOT/"tests"/script,"--exe",exe],timeout=240)
    print("Ready",exe.relative_to(ROOT))


if __name__ == "__main__":
    main()
