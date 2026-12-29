# SPDX-License-Identifier: MIT
"""Build the offline development kit from an explicit source list and synthetic data."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT/"build/mcp-kit/rove-history-mcp-lab.zip"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fixture(room):
    lines = []
    for i in range(6 if room else 60):
        capture = i * 10000000
        delay = (8 if i == 3 else 1) if room else (9 if i in (20, 40) else 1)
        visible = capture + delay * 1000000

        def append(kind, seq, value):
            lines.append(f"RN1 lab {kind} {seq} {capture} {visible} {value}\n")

        append(1, i+1, 21000+100*i if room else 20000+10*i+2000*(i >= 30))
        if i % 2 == 0:
            append(2, i//2+1, 45000+50*i if room else 40000+100*(i % 8))
        if not room and i % 10 == 0:
            append(3, i//10+1, i//10)
    body = "".join(lines).encode()
    return b"RN1-HISTORY\n"+body+b"END "+sha(body).encode()+b"\n"


def build():
    entries = {}
    for name in ("LICENSE", "docs/MCP-KIT.md", "tools/observation_mcp.py", "tools/rove_node.py",
                 "examples/observation_client.js", "tests/stdio_peer.js", "tests/observation_mcp.py"):
        path = ROOT/name
        if path.resolve() != path or not path.is_file():
            raise ValueError("invalid source")
        src = path.read_text(encoding="utf8")
        if name == "tools/rove_node.py":
            src, _ = src.split('\nif __name__ == "__main__":')
        entries["README.md" if name == "docs/MCP-KIT.md" else name] = src.encode()
    for alias, expected in (
        ("room", "820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"),
        ("h5", "7755db32d1def6652a30135567dabb3f41fe15e0736b974d67468d93641f570a"),
    ):
        data = fixture(alias == "room")
        if sha(data) != expected:
            raise ValueError("fixture drift")
        entries[f"build/observation-input/{alias}.rn1"] = data
    entries["NOTICE"] = b"""Rove History MCP Lab. Unsigned development sources. MIT.
Copyright (c) 2026 TechABJ. Contact zeruik@qq.com.
Synthetic RN1 fixtures. RN1 module excludes the standalone recorder CLI.
Python and Node.js are external prerequisites. No third-party runtime bundled.
"""
    component = dict(type="application", name="rove-history-mcp-lab", version="0.1.0-dev",
                     author="TechABJ", licenses=[dict(license=dict(id="MIT"))])
    sbom = dict(bomFormat="CycloneDX", specVersion="1.5", version=1, metadata=dict(component=component),
                components=[dict(type="file", name=k, hashes=[dict(alg="SHA-256", content=sha(v))])
                            for k, v in sorted(entries.items())])
    entries["SBOM.cdx.json"] = (json.dumps(sbom, indent=2)+"\n").encode()
    entries["SHA256SUMS"] = "".join(f"{sha(v)}  {k}\n" for k, v in sorted(entries.items())).encode()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as out:
        for name, data in sorted(entries.items()):
            item = zipfile.ZipInfo(name)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            out.writestr(item, data)
    return buf.getvalue()


if __name__ == "__main__":
    blob = build()
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    if TARGET.exists():
        if TARGET.read_bytes() != blob:
            raise SystemExit("Different kit exists. Preserve it before rebuilding.")
    else:
        with TARGET.open("xb") as out:
            out.write(blob)
    print(sha(blob))
