# SPDX-License-Identifier: MIT
"""Standalone source-only room extension, preserving the original SDK modules."""
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import zipfile
if __package__:
    from . import observation_bundle as base
else:
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import observation_bundle as base

ROOT=base.ROOT


def build():
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as work:
        target=Path(work)/"sdk.zip"
        base.build(target)
        with zipfile.ZipFile(target) as z:
            entries={n:z.read(n) for n in z.namelist() if n not in ("SHA256SUMS","SBOM.cdx.json")}
    entries["SDK.md"]=entries.pop("README.md")
    names={n:n for n in ("examples/room_delivery.py","examples/room_progress.js",
                         "examples/observation_client.js","examples/room_progress.py","tests/room_pause.py")}
    names["README.md"]="docs/ROOM-SDK.md"
    for mod in ("room_delivery","recovery_counts","async_evidence","live_progress","observation_mcp",
                "observation_evidence","observation_receipts","receipt_journal","receipt_witness"):
        names["rove_observation/"+mod+".py"]="tools/"+mod+".py"
    for name,path in names.items():
        src=ROOT/path
        if src.resolve()!=src or not src.is_file():
            raise ValueError("source")
        entries[name]=src.read_text(encoding="utf8").encode()
    # Ship the framing library only. No second, unrelated history CLI.
    js=entries["examples/observation_client.js"]
    entries["examples/observation_client.js"]=(js[:js.index(b"const {spawn}")]+
        b"const VERSION = '2025-11-25';\n"+js[js.index(b"async function* frames"):js.index(b"    async open(")]+
        js[js.index(b"    async close()"):js.index(b"async function main(")]+b"module.exports={Client,VERSION};\n")
    entries["NOTICE"]=b"""Rove Observation SDK v1 Preview 2. 1.0.0-preview.2. Unsigned MIT source.
Copyright (c) 2026 TechABJ. Contact zeruik@qq.com.
SDK.md documents the unchanged Preview 1 core. The fixed room lesson adds
optional receipt evidence and a local, read-only MCP stdio example.
Compiler, Python and Node are external prerequisites. No third-party runtime
or ROS software bundled. Shared headers retain development identifiers.
No runtime release, D6 display, device driver or network service.
"""
    def digest(data):
        return sha256(data).hexdigest()
    component=dict(type="library",name="rove-observation-sdk",version="1.0.0-preview.2",
                   author="TechABJ",licenses=[dict(license=dict(id="MIT"))])
    sbom=dict(bomFormat="CycloneDX",specVersion="1.5",version=1,metadata=dict(component=component),
              components=[dict(type="file",name=k,hashes=[dict(alg="SHA-256",content=digest(v))])
                          for k,v in sorted(entries.items())])
    entries["SBOM.cdx.json"]=(json.dumps(sbom,indent=2)+"\n").encode()
    entries["SHA256SUMS"]="".join(f"{digest(v)}  {k}\n" for k,v in sorted(entries.items())).encode()
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w") as z:
        for name,v in sorted(entries.items()):
            item=zipfile.ZipInfo(name)
            item.create_system=3
            item.external_attr=0o100644<<16
            z.writestr(item,v)
    return buf.getvalue()


if __name__=="__main__":
    (ROOT/"build").mkdir(exist_ok=True)
    data=build()
    name=sha256(data).hexdigest()
    path=ROOT/"build"/("room-"+name+".zip")
    if not path.exists():
        with path.open("xb") as out:
            out.write(data)
    if path.read_bytes()!=data:
        raise SystemExit("archive mismatch")
    print(name)
