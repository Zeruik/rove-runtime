#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bundle an audited source manifest and an explicitly built release image."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import io
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from verify import read_manifest


def scan_binary(binary, windows):
    if windows:
        if binary[:2] != b"MZ" or len(binary) < 64:
            raise ValueError("expected Windows executable")
        pos = struct.unpack_from("<I",binary,60)[0]
        if binary[pos:pos+6] != b"PE\0\0\x64\x86":
            raise ValueError("expected x64 PE")
    elif binary[:6] != b"\x7fELF\x02\x01" or binary[18:20] != b"\x3e\0":
        raise ValueError("expected x86_64 ELF")
    if re.search(rb"(?i)(?<![a-z0-9])[a-z]:[\\/]|/(?:home|mnt|users|build)/|"
                 rb"gh[pousr]_[A-Za-z0-9]{24,}|github_pat_[A-Za-z0-9_]{30,}|"
                 rb"-----BEGIN [A-Z ]*PRIVATE KEY-----",binary.replace(b"\x00",b"")):
        raise ValueError("inspect possible path or credential")
    for tag in (str(ROOT),ROOT.as_posix(),str(ROOT.parent)):
        if len(tag) > 4 and tag.encode().lower() in binary.lower():
            raise ValueError("build root in binary")
    if b"TechABJ <zeruik@qq.com>" not in binary.replace(b"\x00",b""):
        raise ValueError("unexpected contact")


def package(mode, exe, folder):
    version = (ROOT/"VERSION").read_text().strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z]+\.[0-9]+)?",version):
        raise ValueError("version")
    names = read_manifest()
    for stem in ("worker","delivery","wake"):
        required = {"include/rove/"+stem+".hpp","examples/"+stem+"_sdk.cpp"}
        if not required.issubset(names):
            raise ValueError("missing SDK files for "+stem)
    if not {"include/rove/display_lease.hpp","examples/expiry_sdk.cpp","examples/worker.cpp","examples/delivery.cpp","src/local_wait.hpp",
            "src/platform.hpp","src/paths.hpp","brand/worker.rc","brand/delivery.rc"}.issubset(names):
        raise ValueError("incomplete client sources or resources")
    content = {name:(ROOT/name).read_bytes() for name in names}
    windows = mode == "windows"
    executable = "bin/rove-runtime"+(".exe" if windows else "")
    executables = {executable}
    if mode != "source":
        if not exe or not exe.is_file() or not exe.resolve().is_relative_to((ROOT/"build").resolve()):
            raise ValueError("choose a trusted build in the project build folder")
        if windows != (os.name=="nt"):
            raise ValueError("package on the target host")
        binary = exe.read_bytes()
        scan_binary(binary,windows)
        actual = subprocess.check_output([str(exe.resolve()),"version"],timeout=10,text=True).strip()
        if actual != version:
            raise ValueError("build version")
        manager = "rove-manage"+(".exe" if windows else "")
        preview = "rove-preview"+(".exe" if windows else "")
        notify = "rove-notify"+(".exe" if windows else "")
        clients = ["rove-"+stem+(".exe" if windows else "") for stem in ("worker","delivery")]
        helper = {"bin/"+tool:exe.with_name(tool) for tool in (manager,preview,notify,*clients)}
        if windows:
            helper["RoveSetup.exe"] = exe.with_name("RoveSetup.exe")
        executables.update(helper)
        content[executable] = binary
        for name, item in helper.items():
            if item.resolve(strict=True).parent != exe.resolve().parent or item.is_symlink():
                raise ValueError("unexpected setup image path")
            content[name] = item.read_bytes()
            scan_binary(content[name],windows)
        if subprocess.check_output([helper["bin/"+notify].resolve(),"--version"],
                                   timeout=10).splitlines()[:1] != [version.encode()]:
            raise ValueError("notify build version")
        for tool in clients:
            key = "bin/"+tool
            info = subprocess.check_output([helper[key].resolve(),"--version"],timeout=10).splitlines()
            if info != [version.encode(),b"TechABJ <zeruik@qq.com>"]:
                raise ValueError("client version or attribution mismatch in "+key)
            if windows and tool.encode("utf-16-le") not in content[key]:
                raise ValueError("missing original filename resource in "+key)
        for name in executables:
            data = content[name]
            if windows and version.encode("utf-16-le") not in data:
                raise ValueError("missing product resource version in "+name)
            names[name] = hashlib.sha256(data).hexdigest()
    content["SHA256SUMS"] = "".join(names[k]+"  "+k+"\n" for k in sorted(names)).encode()
    stem = f"rove-runtime-{version}-"+("source" if mode=="source" else mode+"-x86_64")
    out = folder / (stem+(".tar.gz" if mode=="linux" else ".zip"))
    if out.exists():
        raise FileExistsError("choose a fresh output folder")
    if mode != "linux":
        with zipfile.ZipFile(out,"x") as archive:
            for name,data in sorted(content.items()):
                member = zipfile.ZipInfo(stem+"/"+name,(2026,12,27,0,0,0))
                member.compress_type = zipfile.ZIP_DEFLATED
                member.create_system = 3
                member.external_attr = (0o100755 if name in executables else 0o100644)<<16
                archive.writestr(member,data)
        with zipfile.ZipFile(out) as archive:
            actual = {n[len(stem)+1:]:archive.read(n) for n in archive.namelist()}
    else:
        with out.open("xb") as f, gzip.GzipFile(fileobj=f,mode="wb",mtime=0,filename="") as gz, \
                tarfile.open(fileobj=gz,mode="w|",format=tarfile.USTAR_FORMAT) as archive:
            for name,data in sorted(content.items()):
                member = tarfile.TarInfo(stem+"/"+name)
                member.mode = 0o755 if name in executables else 0o644
                member.size = len(data)
                archive.addfile(member,io.BytesIO(data))
        with tarfile.open(out) as archive:
            actual = {m.name[len(stem)+1:]:archive.extractfile(m).read() for m in archive}
    if actual != content:
        raise ValueError("archive does not match source")
    print(hashlib.sha256(out.read_bytes()).hexdigest()+"  "+out.name)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("platform",choices=["source","windows","linux"])
    parser.add_argument("--exe",type=Path)
    parser.add_argument("--out",type=Path,default=Path("dist"))
    args = parser.parse_args()
    dest = (ROOT / args.out).resolve()
    if not dest.is_relative_to(ROOT/"dist"):
        parser.error("output must be under dist/")
    dest.mkdir(parents=True,exist_ok=True)
    package(args.platform,args.exe,dest)


if __name__ == "__main__":
    main()
