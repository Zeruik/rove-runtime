# SPDX-License-Identifier: MIT
"""Check the exact SDK preview artifact against an independently recorded lesson."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = "c8b0901f7b45491bd31510e0b9ce92b0266b69be23d2e44a9fa35d0bbd4e2545"


def verify(kit):
    if hashlib.sha256(kit.read_bytes()).hexdigest()!=EXPECTED:
        raise ValueError("unexpected H4 Preview 1 source bytes")
    with zipfile.ZipFile(kit) as z:
        allowed={"runtime.hpp","wire.hpp","pull.hpp","display.hpp","room.hpp","notice.hpp"}
        if {Path(p).name for p in z.namelist() if p.endswith(".hpp")}!=allowed:
            raise ValueError("unexpected header set")
        if any(p.endswith((".exe",".dll",".so")) or "supervis" in p for p in z.namelist()):
            raise ValueError("unexpected payload")


if __name__=="__main__":
    if len(sys.argv)!=2 or not __debug__:
        raise SystemExit("sdk_preview.py path-to-lesson.rvr")
    with tempfile.TemporaryDirectory(dir=".") as d:
        folder=Path(d).resolve()
        kit=folder/"kit.zip"
        subprocess.run([sys.executable,"-I","-B",ROOT/"tools/sdk_bundle.py",kit],check=True)
        verify(kit)
        result=json.loads(subprocess.check_output([sys.executable,"-I","-B",
            ROOT/"tests/local_sdk.py",kit,Path(sys.argv[1]).resolve(),folder/"app"],timeout=200))
        assert [result[k] for k in ("normal_B","resume_B","legacy_B","isolated_B")]==[
            7064,10908,10504,7064]
        print("H4 Preview 1",result["platform"],result["kit_sha256"],"20+30 and restart OK")
