# SPDX-License-Identifier: MIT
"""Verify optional read-only history alongside two pinned, unmodified SDK kits."""
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tests"))
from observation_package import unpack, digest, run, H5, V1, PY
sys.path.insert(0, str(ROOT/"tools"))
from audit import check_text

LAB = "8ecc93919291963bf9bcd9ba1cd8c509a2a3a62c9de4712ee9cef3805fbe05af"
BODY = {"room":"5c1b1d10530eba14e2b1d10729cdd8e458f42379bf6a2080b3a2fc847fcda7aa",
        "h5":"655cf51caf96b925918458c039bd257a95855134f4b0ead0998e32bab1b13e29"}


def verify(base):
    sdk, lab, old = (base/x for x in ("SDK", "MCP", "H5"))
    unpack(ROOT/"build/obs-release/final.zip", V1, sdk)
    unpack(ROOT/"build/mcp-kit/rove-history-mcp-lab.zip", LAB, lab)
    unpack(ROOT/"build/h5p1/rove-local-sdk-h5-preview.1.zip", H5, old)
    before = {p:digest(p) for p in base.rglob("*") if p.is_file()}
    for p in lab.rglob("*"):
        if p.is_file():
            check_text(p.relative_to(lab).as_posix(), p.read_text(encoding="utf8"))
    assert (lab/"LICENSE").read_bytes() == (sdk/"LICENSE").read_bytes()
    meta = json.loads((lab/"SBOM.cdx.json").read_bytes())["metadata"]["component"]
    assert meta["author"] == "TechABJ" and meta["licenses"] == [{"license":{"id":"MIT"}}]
    sys.path.insert(0, str(sdk))
    import rove_observation as obs
    assert Path(obs.__file__).parent == sdk/"rove_observation" and obs.API_VERSION == 1
    report = dict(platform=sys.platform, kit=LAB, sdk=V1, old=H5, checks={})
    peer = None
    if sys.platform == "win32":
        peer = json.loads(run(["node","-"], (ROOT/"tests/mcp_companion.js").read_bytes(), cwd=lab))
        report.update(node=peer["node"], servers=["Windows","Ubuntu WSL"], cleanEOF=4, drainedReplies=8)
    for alias, body in BODY.items():
        path = lab/"build/observation-input"/(alias+".rn1")
        rows = obs.history(path, expected_sha256=body)
        try:
            obs.history(path, expected_sha256=digest(path))
        except ValueError as exc:
            assert str(exc) == "receipt_mismatch"
        else:
            raise AssertionError("file hash used as body receipt")
        legacy = run(PY+["-S",str(old/"rove_sdk/rove_node.py"),"--history"], path.read_bytes(), cwd=old)
        assert rows == [json.loads(line) for line in legacy.splitlines()]
        check = dict(archive=len(rows), receipt=body, file=digest(path), swapped="receipt_mismatch")
        if peer:
            assert peer[alias]["protocol"] == "2025-11-25"
            for k, kind in enumerate(("temperature","humidity"),1):
                page = peer[alias]["results"][kind]
                c = page["coverage"]
                assert c["fileSha256"] == digest(path) and c["archive"] == alias
                assert c["missingSequences"] == [] and c["clock"] == "sim_ns"
                ref = [r for r in rows if r["kind"] == k]
                assert all(r["unit"] == c["unit"] and r["event"] == "history" for r in ref)
                assert page["rows"] == [dict(seq=r["seq"], value=r["value"], captureNs=r["capture"],
                    visibleNs=r["visible"], ageNs=r["visible"]-r["capture"],
                    expiredAtVisibility=r["visible"]-r["capture"] >= 8000000) for r in ref]
                assert c["expiredSequences"] == [r["seq"] for r in page["rows"] if r["expiredAtVisibility"]]
                check[kind] = dict(rows=len(ref), pages=page["pages"], expired=c["expiredSequences"])
        report["checks"][alias] = check
    assert before == {p:digest(p) for p in base.rglob("*") if p.is_file()}
    return report


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        print(json.dumps(verify(Path(tmp)), separators=(",",":")))
