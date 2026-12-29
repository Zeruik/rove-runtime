# SPDX-License-Identifier: MIT
"""Build the offline development kit from an explicit source list."""
import hashlib
import io
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT/"build/evidence-kit/rove-observation-evidence-v1-dev.zip"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def build():
    entries = {}
    cuts = {"tools/rove_node.py":'\nif __name__ == "__main__":',
            "tools/rove_graph.py":"\ndef number(token):"}
    for name in ("LICENSE","docs/OBSERVATION-EVIDENCE.md","tools/observation_evidence.py",
                 "tools/observation_receipts.py","tools/receipt_journal.py","tools/receipt_witness.py",
                 "tools/rove_node.py","tools/rove_graph.py","tools/rove_fanout.py",
                 "examples/room_receipts.py","examples/room_evidence.py","tests/evidence_flow.py"):
        path = ROOT/name
        if path.resolve()!=path or not path.is_file():
            raise ValueError("invalid source")
        src = path.read_text(encoding="utf8")
        if name in cuts:
            src, _ = src.split(cuts[name])
        entries["README.md" if name.endswith(".md") else name] = src.encode()
    entries["NOTICE"] = b"""Rove Observation Evidence v1. Unsigned development kit. MIT.
Copyright (c) 2026 TechABJ. Contact zeruik@qq.com.
Python is an external prerequisite. No third-party runtime bundled.
Only graph descriptors and validation helpers are included from rove_graph.
The standalone recorder CLI is excluded from rove_node.
No runtime, desktop client, MCP server or ROS package included.
"""
    component = dict(type="library", name="rove-observation-evidence", version="1.0.0-dev",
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
