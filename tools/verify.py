#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify content of a source or portable release. Does not execute package files."""
import hashlib
from pathlib import Path, PurePosixPath
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def read_manifest(root=ROOT):
    checked = {}
    lines = (root/"SHA256SUMS").read_text(encoding="utf-8").splitlines()
    for line in lines:
        entry = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._/-]+)", line)
        if not entry:
            raise ValueError("invalid manifest entry")
        digest, name = entry.groups()
        rel = PurePosixPath(name)
        if (rel.is_absolute() or ".." in rel.parts or rel.as_posix() != name or name in checked
                or name == "SHA256SUMS" or not name):
            raise ValueError("unsafe or duplicate path")
        item = root/rel
        if item.is_symlink() or not item.is_file() or item.resolve() != item.absolute():
            raise ValueError("missing or redirected file: "+name)
        if hashlib.sha256(item.read_bytes()).hexdigest() != digest:
            raise ValueError("content mismatch: "+name)
        checked[name] = digest
    if not {"VERSION", "LICENSE", "NOTICE", "README.md","tools/verify.py"}.issubset(checked):
        raise ValueError("incomplete manifest")
    return checked


if __name__ == "__main__":
    try:
        print("Verified",len(read_manifest()),"listed files")
    except (OSError,ValueError) as e:
        print("Verification failed:",str(e) if isinstance(e,ValueError) else type(e).__name__,file=sys.stderr)
        sys.exit(1)
