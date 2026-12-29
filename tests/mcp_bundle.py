# SPDX-License-Identifier: MIT
"""Offline checkout acceptance. Requires the frozen H5 kit and a fresh lab build."""
import io
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.mcp_bundle import build, TARGET, sha
from tools.audit import check_text
from tools.observation_entry import history


def verify():
    blob = TARGET.read_bytes()
    assert blob == build()
    old = (ROOT/"build/h5p1/rove-local-sdk-h5-preview.1.zip").read_bytes()
    assert sha(old) == "fa42a2cdda1f7beab7709a47d1ce2ce67277b4342005b5687a03cff57f003f38"
    report = dict(platform=sys.platform, python=sys.version.split()[0], sha256=sha(blob),
                  size=len(blob), h5Zip=sha(old), h5Rows={}, node=[], examples={})
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        kit = Path(tmp)/"本地 MCP kit"
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            assert len(z.namelist()) == len(set(z.namelist())) == 12
            entries = {n:z.read(n) for n in z.namelist()}
            for n, data in entries.items():
                assert not Path(n).is_absolute() and ".." not in Path(n).parts
                check_text(n, data.decode())
            sums = {n:sha(v) for n, v in entries.items() if n != "SHA256SUMS"}
            assert entries["SHA256SUMS"].decode() == "".join(f"{sums[k]}  {k}\n" for k in sorted(sums))
            sbom = json.loads(entries["SBOM.cdx.json"])
            del sums["SBOM.cdx.json"]
            assert sums == {f["name"]:f["hashes"][0]["content"] for f in sbom["components"]}
            z.extractall(kit)
        with zipfile.ZipFile(io.BytesIO(old)) as z:
            reader = Path(tmp)/"old.py"
            reader.write_bytes(z.read("rove_sdk/rove_node.py"))
        python = [sys.executable, "-I", "-B", "-S"]

        def run(args, data=b""):
            proc = sp.run(args, cwd=kit, input=data, capture_output=True, timeout=45)
            if proc.returncode:
                raise RuntimeError(proc.stderr.decode(errors="replace")[:500])
            return proc.stdout

        for alias, count in (("room",9), ("h5",96)):
            path = kit/"build/observation-input"/(alias+".rn1")
            raw = run(python+[str(reader),"--history"], path.read_bytes())
            ref = [json.loads(row) for row in raw.splitlines()]
            assert len(ref) == count and ref == history(path)
            report["h5Rows"][alias] = count
        report["pythonSuite"] = json.loads(run(python+["tests/observation_mcp.py"]))
        if sys.platform == "win32":
            for alias, kind, expected in (("room","temperature",[4]), ("h5","humidity",[11,21])):
                example = json.loads(run(["node","examples/observation_client.js",alias,kind]))
                assert example["coverage"]["expiredSequences"] == expected
                assert len(example["rows"]) == (6 if alias == "room" else 30)
                report["examples"][alias] = len(example["rows"])
            for opts in ([], ["--wsl"]):
                report["node"].append(json.loads(run(["node","tests/stdio_peer.js"]+opts)))
        assert entries == {p.relative_to(kit).as_posix():p.read_bytes()
                           for p in kit.rglob("*") if p.is_file()}
    return report


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    print(json.dumps(verify(), separators=(",",":")))
