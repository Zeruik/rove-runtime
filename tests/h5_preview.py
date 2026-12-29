# SPDX-License-Identifier: MIT
"""Verify the exact H5 preview as an isolated portable source install."""
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from local_candidate import test, sha

ROOT = Path(__file__).resolve().parents[1]
PIN = "fa42a2cdda1f7beab7709a47d1ce2ce67277b4342005b5687a03cff57f003f38"


def main():
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        root = Path(tmp).resolve()
        data = root/"work"
        data.mkdir()
        package = root/"h5.zip"
        sp.run([sys.executable,"-I","-B",ROOT/"tools/local_bundle.py",package],
               check=True,stdout=sp.PIPE,timeout=30)
        assert sha(package.read_bytes())==PIN
        with tempfile.TemporaryDirectory(dir=root) as install:
            kit = Path(install)/"独立 SDK"
            result = test(package,PIN,kit,data)
            before = {f:sha(f.read_bytes()) for f in data.rglob("*") if f.is_file()}
            assert {f.name for f in before} >= {"fixed.rvr","a.rcp","default.rn1","index.rwi"}
        assert not kit.exists() and before == {
            f:sha(f.read_bytes()) for f in data.rglob("*") if f.is_file()}
        print(json.dumps(dict(**result,retained_files=len(before),portable_removal=True)))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    main()
