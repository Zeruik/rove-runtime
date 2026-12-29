# SPDX-License-Identifier: MIT
"""Deterministic source-only local observation kit. Never replace existing files."""
import argparse
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def build(target):
    files = {name: name for name in (
        "LICENSE", "include/rove/runtime.hpp", "include/rove/wire.hpp",
        "include/rove/local_graph.hpp", "examples/room_observe.cpp",
        "examples/room_observe.py", "tests/room_contract.py")}
    files["README.md"] = "docs/OBSERVATION-SDK.md"
    files["rove_observation/__init__.py"] = "tools/observation_entry.py"
    for mod in ("node", "graph", "local", "fanout", "recovery"):
        files[f"rove_observation/rove_{mod}.py"] = f"tools/rove_{mod}.py"
    entries = {}
    for name, source in files.items():
        path = ROOT/source
        if path.resolve()!=path or not path.is_file():
            raise ValueError("invalid input")
        entries[name] = path.read_text(encoding="utf8").encode()
    entries["NOTICE"] = b"""Rove Observation SDK v1 development checkpoint. Unsigned. MIT.
Copyright (c) 2026 TechABJ. Contact zeruik@qq.com.
External compiler and Python interpreter not included.
Shared headers retain their development version. No runtime or D6 release.
"""
    def sha(data):
        return hashlib.sha256(data).hexdigest()
    component = dict(type="library",name="rove-observation-sdk",version="1-dev",author="TechABJ",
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
