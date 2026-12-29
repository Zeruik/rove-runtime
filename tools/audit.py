#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Local preflight for an explicitly staged release. No network calls or credentials."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import struct
import subprocess
import sys
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from verify import read_manifest

CONTACT = "zeruik@qq.com"
OWNER = "TechABJ"
LICENSES = {
    "licenses/MinGW-runtime.txt":"1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f",
    "licenses/winpthreads.txt":"63263614cdd29f2f93cba85e992f041b31f9fc7b4033692f31269489a8a1b177",
    "licenses/GCC-exception-3.1.txt":"9d6b43ce4d8de0c878bf16b54d8e7a10d9bd42b75178153e3af6a815bdc90f74",
    "licenses/GPL-3.0.txt":"8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903",
}
ROOTS = {"adapters","brand","docs","evidence","examples","include","interfaces","licenses","setup","site","src","tests","tools"}
FILES = set(".github/workflows/noetic.yml .github/workflows/room.yml .github/workflows/verify.yml .gitattributes .gitignore CMakeLists.txt CHANGELOG.md CONTRIBUTING.md LICENSE NOTICE "
            "README.md README.zh-CN.md SBOM.cdx.json VERSION SHA256SUMS".split())
SUFFIXES = set(".hpp .cpp .py .md .svg .png .ico .rc .txt .idl .css .js .json .jsonl .html".split())
CHECKS = {
    "private-key":r"-----BEGIN (?:RSA |OPENSSH |EC |ENCRYPTED )?PRIVATE KEY-----",
    "access-token":r"\b(?:gh[pousr]_[A-Za-z0-9]{24,}|github_pat_[A-Za-z0-9_]{30,}|"
                   r"AKIA[A-Z0-9]{16}|sk-[a-zA-Z0-9_-]{25,})",
    "url-secret":r"https?://[^\s/<>]{1,80}:[^/\s<>]{1,80}@",
    "machine-path":r"(?i)(?<![a-z0-9])(?:[a-z]:[\\/]+(?:users|documents|workspaces|msys64|temp)[\\/]|"
                   r"/(?:home|users|mnt)/[a-z0-9_.-]+/)",
    "author-trailer":r"(?im)^\s*(?:co-authored-by|signed-off-by):",
}
EMAIL = re.compile(r"(?i)\b[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b")


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def check_text(name, text):
    for kind,pattern in CHECKS.items():
        if re.search(pattern,text):
            raise ValueError(kind+" in "+name)
    if any(v.lower() != CONTACT for v in EMAIL.findall(text)):
        raise ValueError("unexpected email in "+name)
    if name.endswith(".md"):
        for ref in re.findall(r"\]\(([^)\s]+)\)",text):
            if ref.startswith(("https://","mailto:","#")):
                continue
            path = (ROOT/name).parent / ref.split("#")[0]
            if not path.resolve().is_relative_to(ROOT) or not path.is_file():
                raise ValueError("missing link in "+name+" -> "+ref)
    if name.endswith(".svg"):
        ElementTree.fromstring(text)
        if re.search(r"(?i)<(?:script|foreignObject)|\bhref\s*=|\bon\w+\s*=",text):
            raise ValueError("active SVG in "+name)


def check_image(name, data):
    if name.endswith(".ico"):
        if data[:6] != struct.pack("<HHH",0,1,4):
            raise ValueError("invalid icon")
        for i,size in enumerate((16,32,64,256)):
            n,offset = struct.unpack_from("<II",data,6+16*i+8)
            if data[offset:offset+n] != (ROOT/f"brand/icon-{size}.png").read_bytes():
                raise ValueError("icon mismatch")
        return
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("invalid PNG")
    pos = 8
    while pos+12 <= len(data):
        length = struct.unpack_from(">I",data,pos)[0]
        kind = data[pos+4:pos+8]
        if kind not in {b"IHDR",b"IDAT",b"IEND",b"sRGB",b"pHYs",b"gAMA",b"cHRM"}:
            raise ValueError("inspect image metadata: "+name+" "+repr(kind))
        pos += 12 + length
        if kind == b"IEND":
            break
    if pos != len(data) or kind != b"IEND":
        raise ValueError("trailing or partial PNG")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write",action="store_true",help="rebuild SHA256SUMS from reviewed staged files")
    p.add_argument("--committed",action="store_true",help="also verify the latest Git attribution")
    a = p.parse_args()
    names = [raw.decode("utf-8") for raw in git("ls-files","--cached","-z").split(b"\0") if raw]
    mandatory = (FILES-{"SHA256SUMS"}) | set(LICENSES)
    if not mandatory.issubset(names):
        raise ValueError("missing staged files: "+str(sorted(mandatory-set(names))))
    if git("diff","--name-only","--", ".",":(exclude)SHA256SUMS"):
        raise ValueError("unstaged changes to reviewed files")
    version = (ROOT/"VERSION").read_text().strip()
    hashes = {}
    for name in sorted(names):
        if name == "SHA256SUMS":
            continue
        path = PurePosixPath(name)
        if not re.fullmatch(r"[a-zA-Z0-9_./-]+",name) or ".." in path.parts:
            raise ValueError("path spelling")
        if name not in FILES and (path.parts[0] not in ROOTS or path.suffix not in SUFFIXES
                                  or any(x.startswith(".") for x in path.parts)):
            raise ValueError("file outside release scope: "+name)
        item = ROOT/name
        if item.resolve() != item.absolute() or item.is_symlink() or not item.is_file():
            raise ValueError("redirected file "+name)
        data = item.read_bytes()
        if not 0 < len(data) <= 2_000_000:
            raise ValueError("unexpected size: "+name)
        digest = hashlib.sha256(data).hexdigest()
        hashes[name] = digest
        if name in LICENSES:
            if digest != LICENSES[name]:
                raise ValueError("altered license "+name)
            continue
        if path.suffix in (".png",".ico"):
            check_image(name,data)
            continue
        text = data.decode("utf-8")
        check_text(name,text)
        if name in ("README.md","README.zh-CN.md","NOTICE","brand/rove.rc","brand/preview.rc","brand/notify.rc","brand/worker.rc","brand/delivery.rc","setup/windows.rc","setup/manager.rc","site/index.html",
                    "include/rove/runtime.hpp","CHANGELOG.md","tests/conformance.py","SBOM.cdx.json"):
            if version not in text:
                raise ValueError("version missing in "+name)
        if name in ("README.md","README.zh-CN.md","NOTICE","brand/rove.rc","brand/preview.rc","brand/notify.rc","brand/worker.rc","brand/delivery.rc","setup/windows.rc","setup/manager.rc","site/index.html","LICENSE"):
            if OWNER not in text or (name != "LICENSE" and CONTACT not in text):
                raise ValueError("attribution: "+name)
    sbom = json.loads((ROOT/"SBOM.cdx.json").read_text(encoding="utf-8"))
    if sbom["metadata"]["component"]["author"] != OWNER or len(sbom["components"]) < 6:
        raise ValueError("SBOM metadata")
    generated = "".join(value+"  "+name+"\n" for name,value in hashes.items())
    if a.write:
        (ROOT/"SHA256SUMS").write_text(generated,encoding="utf-8",newline="\n")
    elif "SHA256SUMS" not in names or git("diff","--name-only","--","SHA256SUMS"):
        raise ValueError("manifest must be staged and unmodified")
    if read_manifest() != hashes:
        raise ValueError("manifest stale")
    if a.committed:
        author = git("log","-1","--format=%an%n%ae%n%cn%n%ce").decode().splitlines()
        if author != [OWNER,CONTACT,OWNER,CONTACT]:
            raise ValueError("unexpected release identity")
        if git("diff","--cached","--name-only"):
            raise ValueError("uncommitted changes")
        check_text("commit",git("log","-1","--format=%B").decode())
    print("PASS",len(hashes),"reviewed files plus manifest,",len(LICENSES),"pinned notices,",version)


if __name__ == "__main__":
    main()
