# SPDX-License-Identifier: MIT
"""Deterministic standalone room/1 source supplement."""
from hashlib import sha256
import io
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
VERSION="1.0.0-preview.2"
NAME="rove-room-sdk-"+VERSION+".zip"


def build():
    import sys
    sys.path.insert(0,str(ROOT))
    from tools import room_kit
    prior=room_kit.build()
    if sha256(prior).hexdigest()!="b23eda10a6108e917846e5d5b4b0082ee97d9f883b23d15068465ab31920337a":
        raise ValueError("prior kit changed")
    with zipfile.ZipFile(io.BytesIO(prior)) as z:
        entries={k:z.read(k) for k in z.namelist() if k not in ("SHA256SUMS","SBOM.cdx.json")}
    for name in ("stats","job","flow","directory","app"):
        key="examples/room_"+name+".py"
        entries[key]=(ROOT/key).read_text(encoding="utf8").encode()
    entries["tools/__init__.py"]=b"# SPDX-License-Identifier: MIT\n"
    entries["tools/rove_node.py"]=b"# SPDX-License-Identifier: MIT\nfrom rove_observation.rove_node import MAGIC, history\n"
    entries["tools/room_csv.py"]=(ROOT/"tools/room_csv.py").read_text(encoding="utf8").encode()
    entries["README.md"]=(ROOT/"docs/ROOM-KIT-2.md").read_text(encoding="utf8").encode()
    entries["VERSION"]=(VERSION+"\n").encode()
    entries["NOTICE"]=b"""Rove Room SDK 1.0.0-preview.2. Unsigned MIT source.
Copyright (c) 2026 TechABJ. Contact zeruik@qq.com.
External prerequisites are Python 3.10+ including sqlite3 and a C++17 compiler.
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
