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
    p.add_argument("--with-setup", action="store_true", help="build the optional per-user manager and Windows setup")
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
    preview = out / ("rove-preview"+EXT)
    preview_links = []
    if WIN:
        res = out / "preview-resource.o"
        run([windres,"-I.","-i","brand/preview.rc","-O","coff","-o",res])
        preview_links = [res,"-lpsapi"]
    run([cxx,*flags,"src/preview.cpp",*preview_links,"-o",preview])
    def build_client(stem, options):
        target = out / ("rove-"+stem+EXT)
        links = []
        if WIN:
            resource = out / (stem+"-resource.o")
            run([windres,"-I.","-i","brand/"+stem+".rc","-O","coff","-o",resource])
            links = [resource,"-lpsapi"]
        run([cxx,*flags,*options,"examples/"+stem+".cpp",*links,"-o",target])
        info = subprocess.check_output([target,"--version"],timeout=10).splitlines()
        if info != [version.encode(),b"TechABJ <zeruik@qq.com>"]:
            raise RuntimeError(stem+" version or attribution mismatch")
        return target

    worker = build_client("worker",["-pthread"])
    delivery = build_client("delivery",[])
    notify = out / ("rove-notify"+EXT)
    notify_links = []
    if WIN:
        res = out / "notify-resource.o"
        run([windres,"-I.","-i","brand/notify.rc","-O","coff","-o",res])
        notify_links = [res]
    run([cxx,*flags,"examples/notify.cpp",*notify_links,"-o",notify])
    if subprocess.check_output([notify,"--version"],timeout=10).splitlines()[:1] != [version.encode()]:
        raise RuntimeError("notify version mismatch")
    if a.with_setup:
        if not WIN and not sys.platform.startswith("linux"):
            p.error("setup is currently available on Windows and Linux")
        manager = out / ("rove-manage"+EXT)
        manage_links = ["-l:libcrypto.so.3"]
        if WIN:
            res = out / "manager-resource.o"
            run([windres,"-I.","-i","setup/manager.rc","-O","coff","-o",res])
            manage_links = [res,"-municode","-lbcrypt"]
        run([cxx,*flags,"setup/manager.cpp",*manage_links,"-o",manager])
        if WIN:
            gui = out / "RoveSetup.exe"
            res = out / "setup-resource.o"
            run([windres,"-I.","-i","setup/windows.rc","-O","coff","-o",res])
            gui_flags = ["-municode","-mwindows",res,"-lole32","-luuid","-lshell32",
                         "-lcomctl32","-lgdi32","-luser32","-lbcrypt"]
            run([cxx,*flags,"setup/windows.cpp",*gui_flags,"-o",gui])
            if a.test:
                test_gui = out / "setup-test.exe"
                run([cxx,*flags,"-DROVE_SETUP_TEST=1","setup/windows.cpp",*gui_flags,"-o",test_gui])
    if a.test:
        run([sys.executable,"-I","-B","tests/notice.py",notify],timeout=180)
        # Standalone GCC process overrides operator new for one allocation fault.
        fault = out/("subscribe-fault"+EXT)
        run([cxx,*flags,"-O0","tests/subscribe_fault.cpp","-o",fault])
        run([fault],timeout=30)
        ppc = out/("rove-ppc"+EXT)
        run([cxx,*flags,"examples/ppc.cpp",*(["-lpsapi"] if WIN else []),"-o",ppc])
        run([ppc,"check"],timeout=30)
        for check in ("visibility_edges.py","visibility_ledger.py"):
            run([sys.executable,"-I","-B",ROOT/"tests"/check],timeout=30,stdout=subprocess.DEVNULL)
        run([sys.executable,"-I","-B",ROOT/"tools/visibility.py","poll","deadline","--exe",worker],
            timeout=30,stdout=subprocess.DEVNULL)
        run([worker,"50"],timeout=30)
        run([worker,"50","--event"],timeout=30)
        run([worker,"50","--event","--screen"],timeout=30)
        for stem,source in (("expiry_edges","tests/expiry_edges.cpp"),("expiry_sdk","examples/expiry_sdk.cpp"),
                            ("wake_edges","tests/wake_edges.cpp"),("wake_sdk","examples/wake_sdk.cpp"),
                            ("worker_edges","tests/worker_edges.cpp"),("worker_sdk","examples/worker_sdk.cpp")):
            target = out / (stem+EXT)
            run([cxx,*flags,"-pthread",source,"-o",target])
            run([target],timeout=30)
        run([delivery,"--trace"],timeout=30)
        for name,source in (("delivery_edges","tests/delivery_edges.cpp"),
                            ("delivery_sdk","examples/delivery_sdk.cpp"),
                            ("room","examples/room.cpp"),("rove-tests","tests/runtime.cpp"),
                            ("visibility","tests/visibility.cpp"),("preview_review","tests/preview_review.cpp"),
                            ("display","tests/display.cpp"),("resume","tests/resume.cpp"),("imu","tests/imu.cpp")):
            target = out / (name+EXT)
            run([cxx,*flags,source,"-o",target])
            run([target],timeout=30)
        for script in ("conformance.py","adapters.py","faults.py"):
            run([sys.executable,"-I","-B",ROOT/"tests"/script,"--exe",exe],timeout=240)
    print("Ready",exe.relative_to(ROOT))


if __name__ == "__main__":
    main()
