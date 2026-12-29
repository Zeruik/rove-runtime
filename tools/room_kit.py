# SPDX-License-Identifier: MIT
"""Deterministic standalone room/1 source supplement."""
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
VERSION="1.0.0-preview.1"
NAME="rove-room-sdk-"+VERSION+".zip"


def build():
    inventory=json.loads((ROOT/"evidence/room-cli.cdx.json").read_bytes())
    entries={}
    for component in inventory["components"]:
        key=component["name"]
        data=(ROOT/key).read_text(encoding="utf8").encode()
        if sha256(data).hexdigest()!=component["hashes"][0]["content"]:
            raise ValueError("source changed "+key)
        if not key.startswith("tests/"):
            entries[key]=data
    for key in ("LICENSE","include/rove/local_graph.hpp","include/rove/wire.hpp","include/rove/runtime.hpp"):
        entries[key]=(ROOT/key).read_text(encoding="utf8").encode()
    entries["rove_observation/rove_node.py"]=(ROOT/"tools/rove_node.py").read_text(encoding="utf8").encode()
    entries["rove_observation/__init__.py"]=b"# SPDX-License-Identifier: MIT\n"
    entries["README.md"]=(ROOT/"docs/ROOM-KIT.md").read_text(encoding="utf8").encode()
    entries["VERSION"]=(VERSION+"\n").encode()
    check=(ROOT/"tests/room_cli.py").read_text(encoding="utf8")
    entries["tests/room_cli.py"]=(check.split('"""')[0]+check[check.index("import json"):check.index("def main():")]+
        check[check.index("def verify():"):check.index("    if len(sys.argv)==1:")]+
        '    if sys.argv[1:]!=["verify"]:\n        raise SystemExit("use verify")\n    verify()\n').encode()
    entries["NOTICE"]=b"""Rove Room SDK 1.0.0-preview.1. Unsigned MIT source.
Copyright (c) 2026 TechABJ. Contact zeruik@qq.com.
External tools are Python 3.10+ and a C++17 compiler.
No third-party runtime, ROS, device or display software bundled.
"""
    def digest(data):
        return sha256(data).hexdigest()
    component=dict(type="library",name="rove-room-sdk",version=VERSION,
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


def save(directory):
    directory.mkdir(parents=True,exist_ok=True)
    data=build()
    pin=sha256(data).hexdigest()
    for key,payload in ((NAME,data),("SHA256SUMS",f"{pin}  {NAME}\n".encode())):
        path=directory/key
        if not path.exists():
            with path.open("xb") as f:
                f.write(payload)
        if path.read_bytes()!=payload:
            raise ValueError("existing artifact differs")
    print(NAME,pin,len(data),flush=True)
    return directory/NAME


if __name__=="__main__":
    save(ROOT/"build"/("room-kit-"+VERSION))
