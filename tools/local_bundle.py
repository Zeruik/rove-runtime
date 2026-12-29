# SPDX-License-Identifier: MIT
"""Deterministic, local-only source candidate. H4 packaging stays separate."""
from pathlib import Path
import argparse
import hashlib
import json
import sys
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from sdk_bundle import ROOT, FILES


def build(target):
    files = dict(FILES)
    files.update({"README.md":"docs/LOCAL-CANDIDATE.md","run.py":"tools/local_cli.py",
                  "rove_sdk/__init__.py":"tools/local_entry.py","h4.py":"tools/sdk_cli.py",
                  "rove_sdk/sdk_entry.py":"tools/sdk_entry.py"})
    for name in ("examples/node.cpp","src/platform.hpp","src/paths.hpp"):
        files[name] = name
    for name in ("continuous","window","node","session"):
        files[f"rove_sdk/rove_{name}.py"] = f"tools/rove_{name}.py"
    entries = {}
    for name, source in files.items():
        path = ROOT/source
        if path.resolve()!=path or not path.is_file():
            raise ValueError("invalid input")
        entries[name] = path.read_text(encoding="utf8").encode()
    entries["NOTICE"] = b"""Rove Local SDK development candidate. Unsigned. MIT.
Copyright (c) 2026 TechABJ. Contact zeruik@qq.com.
External compiler and Python interpreter not included. No runtime release.
Shared runtime headers retain their development version. D6 is excluded.
"""
    def sha(data):
        return hashlib.sha256(data).hexdigest()
    component = dict(type="library",name="rove-local-sdk",version="dev-rcs1",author="TechABJ",
                     licenses=[dict(license=dict(id="MIT"))])
    sbom = dict(bomFormat="CycloneDX",specVersion="1.5",version=1,metadata=dict(component=component),
                components=[dict(type="file",name=k,hashes=[dict(alg="SHA-256",content=sha(v))])
                            for k,v in sorted(entries.items())])
    entries["SBOM.cdx.json"] = (json.dumps(sbom,indent=2)+"\n").encode()
    entries["SHA256SUMS"] = "".join(f"{sha(v)}  {k}\n" for k,v in sorted(entries.items())).encode()
    with zipfile.ZipFile(target,"x") as out:
        for name,data in sorted(entries.items()):
            item = zipfile.ZipInfo(name)
            item.create_system = 3
            item.external_attr = 0o100644<<16
            out.writestr(item,data)
    return sha(target.read_bytes())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("target",type=Path)
    print(build(p.parse_args().target))
