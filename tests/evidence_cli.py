# SPDX-License-Identifier: MIT
"""Cold CLI acceptance of the pinned, standalone development kit."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tests"))
from observation_package import unpack

PIN = "64630fcddb385d8b4c8f670205f91ecee24f9b4a3a4f4a2e364a8490d2e9a4ff"


def accept(folder):
    kit = folder/"离线 evidence"
    unpack(ROOT/"build/evidence-kit/rove-observation-evidence-v1-dev.zip", PIN, kit)

    def files():
        return {p:p.read_bytes() for p in kit.rglob("*") if p.is_file()}

    def cli(*args, reject=False):
        p = subprocess.run([sys.executable,"-I","-B","-S","examples/room_evidence.py",*args],
                           cwd=kit, capture_output=True, timeout=20)
        if reject:
            assert p.returncode and not p.stdout and b"No retry" in p.stderr
            return
        assert p.returncode==0 and not p.stderr, p.stderr[:200]
        return json.loads(p.stdout)

    clean = files()
    ordinary = cli()
    assert ordinary["evidenceSaved"] is False and files()==clean
    saved = cli("--save")
    session = saved["session"]
    on_disk = files()
    assert all(on_disk[k]==v for k,v in clean.items())
    assert cli("--inspect",session)==saved
    for key,seq,state in (("ordinary",2,"delivered"),("lagging",2,"gap"),("humidity",3,"unknown")):
        reader = cli("--inspect",session,"--reader",key,"--seq",str(seq))["readers"][key]
        row, = reader["rows"]
        assert row["local"]["delivery"]==state
        assert reader["witness"]["current"]=="unknown" and reader["witness"]["retry"] is False
        assert row==saved["readers"][key]["rows"][seq-1]
    cli("--inspect","../other",reject=True)
    cli("--inspect",session,"--reader","humidity","--seq","4",reject=True)
    assert files()==on_disk
    return dict(platform=sys.platform,python=sys.version.split()[0],zip=PIN,
                defaultWrites=False,reopened=True,filters=3,rejected=2,unchanged=True)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        print(json.dumps(accept(Path(tmp)),separators=(",",":")))
