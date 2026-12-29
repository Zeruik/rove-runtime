#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise only an explicitly trusted, locally built archive in a fresh test root."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True)
    args = p.parse_args()
    archive = args.archive.resolve(strict=True)
    if not archive.is_relative_to(ROOT/"build") and not archive.is_relative_to(ROOT/"dist"):
        p.error("use the project's reviewed build or dist folder")
    version = (ROOT/"VERSION").read_text().strip()
    win = os.name == "nt"
    stem = "rove-runtime-"+version+("-windows-x86_64" if win else "-linux-x86_64")
    if archive.name != stem+(".zip" if win else ".tar.gz"):
        raise ValueError("archive name or platform")
    suffix = ".exe" if win else ""
    binary,manager,preview,notify,worker,delivery = (
        "bin/rove-"+tool+suffix for tool in ("runtime","manage","preview","notify","worker","delivery"))
    programs = {binary,manager,preview,notify,worker,delivery}
    if win:
        with zipfile.ZipFile(archive) as z:
            entries = [(f.filename,z.read(f)) for f in z.infolist()]
    else:
        with tarfile.open(archive) as tar:
            entries = []
            for m in tar:
                if not m.isfile():
                    raise ValueError("non-file member")
                if m.mode != (0o755 if m.name.removeprefix(stem+"/") in programs else 0o644):
                    raise ValueError("unexpected archive mode")
                entries.append((m.name,tar.extractfile(m).read()))
    extra = programs | {"SHA256SUMS"} | ({"RoveSetup.exe"} if win else set())
    contents = {}
    for full,data in entries:
        parts = PurePosixPath(full).parts
        if len(parts)<2 or parts[0]!=stem or ".." in parts or "\\" in full or ":" in full:
            raise ValueError("unsafe relative member")
        name = "/".join(parts[1:])
        if name in contents:
            raise ValueError("duplicate")
        contents[name] = data
    source = {s.split("  ",1)[1]:s.split("  ",1)[0]
              for s in (ROOT/"SHA256SUMS").read_text().splitlines()}
    if set(contents) != set(source)|extra:
        raise ValueError("unexpected package files")
    for stem_name in ("delivery","worker","wake"):
        if not {"include/rove/"+stem_name+".hpp","examples/"+stem_name+"_sdk.cpp"} <= source.keys():
            raise ValueError("missing SDK or standalone example: "+stem_name)
    expected = "".join(hashlib.sha256(contents[k]).hexdigest()+"  "+k+"\n"
                       for k in sorted(contents) if k!="SHA256SUMS")
    if contents["SHA256SUMS"] != expected.encode("ascii"):
        raise ValueError("internal hashes")
    for name,digest in source.items():
        if hashlib.sha256(contents[name]).hexdigest() != digest:
            raise ValueError("source and package differ: "+name)
    temp_root = (ROOT/"build").resolve(strict=True)
    if temp_root.parent != ROOT:
        raise ValueError("test root")
    with tempfile.TemporaryDirectory(dir=temp_root,prefix="install-") as folder:
        root = Path(folder)
        project = root/"独立项目 data"
        project.mkdir()
        capture = project/"温室 模拟.rvr"
        marker = project/"keep.txt"
        marker.write_bytes(b"user-owned")
        def enter(label):
            app = root/label
            app.mkdir()
            for path,data in contents.items():
                item = app/path
                item.parent.mkdir(parents=True,exist_ok=True)
                item.write_bytes(data)
            exe = app/binary
            for name in programs:
                entry = app/name
                if not win and not os.access(entry,os.X_OK):
                    entry.chmod(0o755)
            for client in (worker,delivery):
                lines = subprocess.check_output([app/client,"--version"],cwd=app,timeout=15).splitlines()
                if lines != [version.encode(),b"TechABJ <zeruik@qq.com>"]:
                    raise ValueError("wrong installed client: "+client)
            if subprocess.check_output([app/preview,"version"],timeout=15).decode().strip()!=version:
                raise ValueError("wrong simulation client")
            if subprocess.check_output([app/notify,"--version"],cwd=app,timeout=15).splitlines()[:1] != [version.encode()]:
                raise ValueError("wrong notification client")
            if b"TechABJ <zeruik@qq.com>" not in subprocess.check_output([app/notify,"--help"],cwd=app,timeout=15):
                raise ValueError("notification help")
            result = json.loads(subprocess.check_output([app/manager,"status","--root",
                                                         root/"empty-check"],timeout=15))
            if not result["ok"] or result["current"] or (root/"empty-check").exists():
                raise ValueError("manager unexpected state or write")
            verify = [sys.executable,"-I","-B",app/"tools/verify.py"]
            subprocess.run(verify,check=True,cwd=app,timeout=30)
            if subprocess.check_output([exe,"version"],cwd=app,timeout=15).decode().strip()!=version:
                raise ValueError("wrong version")
            return app,exe,verify
        def uninstall(app):
            for name in contents:
                item = app/name
                if item.read_bytes()!=contents[name]:
                    raise ValueError("modified package file")
                item.unlink()
            for d in sorted((d for d in app.rglob("*") if d.is_dir()),
                            key=lambda p:len(p.parts),reverse=True):
                d.rmdir()
            app.rmdir()
        first,exe,verify = enter("初次 安装")
        subprocess.run([exe,"demo","--scene","greenhouse","--record",capture,"--json"],
                       cwd=first,check=True,stdout=subprocess.DEVNULL,timeout=20)
        before = capture.read_bytes()
        second,other,verify2 = enter("并行 路径 B")
        guide = second/"README.md"
        guide.write_bytes(b"simulated partial update")
        trial = subprocess.run(verify2,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=second,timeout=30)
        if trial.returncode != 1:
            raise ValueError("damaged package not detected")
        guide.write_bytes(contents["README.md"])
        for image in (other,exe):
            raw = subprocess.check_output([image,"replay","--input",capture,"--json"],cwd=root,timeout=20)
            if json.loads(raw.splitlines()[-1])["delivered"] != 180:
                raise ValueError("restart replay")
        uninstall(second)
        subprocess.run(verify,check=True,cwd=first,timeout=30)
        uninstall(first)
        if capture.read_bytes()!=before or marker.read_bytes()!=b"user-owned":
            raise ValueError("user data changed")
        print(json.dumps({"portable":sys.platform,"files":len(contents),"relaunch":True,
                          "separate_paths":True,"integrity_failure_detected":True,
                          "saved_samples":180,"program_files_removed":True,"data_preserved":True}))


if __name__=="__main__":
    main()
