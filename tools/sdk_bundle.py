# SPDX-License-Identifier: MIT
"""Assemble the unsigned local H4 source kit, without building the runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FILES = {"LICENSE":"LICENSE", "README.md":"docs/LOCAL-SDK.md",
         "rove_sdk/__init__.py":"tools/sdk_entry.py", "run.py":"tools/sdk_cli.py",
         "examples/pull.cpp":"examples/pull.cpp"}
for module in ("rove_pull","rove_progress","rove_reader"):
    FILES[f"rove_sdk/{module}.py"]=f"tools/{module}.py"
for header in ("runtime","wire","room","pull","display","notice"):
    name=f"include/rove/{header}.hpp"
    FILES[name]=name


def build(path):
    entries={}
    for name,source in FILES.items():
        loc=ROOT/source
        if loc.resolve()!=loc or not loc.is_file():
            raise ValueError("redirected source")
        entries[name]=loc.read_text(encoding="utf8").encode("utf8")
    entries["NOTICE"]=b"""Rove SDK H4 Preview 1 source kit, unsigned. Copyright (c) 2026 TechABJ
Contact zeruik@qq.com. MIT. Independent civilian software simulation.
The included runtime.hpp retains the unreleased alpha.6 source version.
No runtime release, executables, external interpreters or compilers included.
"""
    component=dict(type="library",name="rove-local-sdk",version="H4-preview.1",author="TechABJ",
                   licenses=[dict(license=dict(id="MIT"))])
    def sha(data):
        return hashlib.sha256(data).hexdigest()
    sbom=dict(bomFormat="CycloneDX",specVersion="1.5",version=1,metadata=dict(component=component),
              components=[dict(type="file",name=name,hashes=[dict(alg="SHA-256",content=sha(data))])
                          for name,data in sorted(entries.items())])
    entries["SBOM.cdx.json"]=(json.dumps(sbom,indent=2)+"\n").encode()
    entries["SHA256SUMS"]="".join(f"{sha(v)}  {k}\n" for k,v in sorted(entries.items())).encode()
    with zipfile.ZipFile(path,"x") as output:
        for name,data in sorted(entries.items()):
            info=zipfile.ZipInfo(name)
            info.create_system=3
            info.external_attr=0o100644<<16
            output.writestr(info,data)
    print(sha(path.read_bytes()),len(entries))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    build(parser.parse_args().output)
