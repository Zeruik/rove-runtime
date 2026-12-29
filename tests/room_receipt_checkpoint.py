# SPDX-License-Identifier: MIT
"""Frozen local compatibility check. No package build, site installation or ROS."""
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tests"))
from room_cancel_candidate import (fixture, prepare, child, record, save, snapshot, tree,
                                   require, PY, run, digest, CHECK, PIN)
from room_suite_check import SUITE, unpack

FILES = {
    "__init__.py": "5be230fa13a76b43315ce684e1e849c7104db7aa30af69f7d91144b4b665e2d3",
    "rove_node.py": "691d7d2ac854f5ec8db63c629ef8ffd587a7cee1da8e91b4d8540179bab74ee2",
    "rove_receipts_v1.py": "2c19f7eb5260f7afb2ae38ae4aa596c902bb0101c0ca9abc97de2a5d625f5699",
}

LEGACY = r"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path.cwd()))
from rove_observation.rove_node import history
assert len(list(history(Path("room.rn1").read_bytes().splitlines(True)))) == 12
count = 0
for case in ("2","3","4","5"):
    for name in ("request","decision","ack"):
        path = Path(case)/name
        if not path.is_file():
            continue
        try:
            next(history(path.read_bytes().splitlines(True)))
        except ValueError:
            count += 1
        else:
            raise AssertionError("old reader emitted a row")
assert count == 9
print(count)
"""

BAD = r"""
from pathlib import Path
import json, sys
sys.path.insert(0, str(Path.cwd()))
from rove_observation import rove_receipts_v1 as sdk
assert sdk.VERSION == 1 and Path(sdk.__file__).resolve().parent == Path.cwd()/"rove_observation"
_, _, (sid, stamp, reader, epoch, _) = json.loads(Path("2/intent").read_bytes())
out = []
for line in Path("before.jsonl").read_bytes().splitlines():
    item = json.loads(line)
    event = item["events"][-1]
    i = int(event[-1])
    key = sid, tuple(stamp), reader, epoch, i
    final = item["expected"][1][i-2]
    versions = [] if final=="idle" else [(1,"pending"),(2,final)]
    result = sdk.observe(key,key,versions,key,event[:-1])
    assert result.caller == item["expected"][2][i-2] != item["actual"][2][i-2]
    out.append(result.reason)
assert out == ["unconfirmed"]*3 + ["conflict"]*2
print(json.dumps(out))
"""


def review(work):
    source, original = fixture(work)
    second = work/"second"
    unpack(ROOT/"build/room-kit-1.0.0-preview.2/rove-room-sdk-1.0.0-preview.2.zip", SUITE, second)
    root = work/"isolated"
    pkg = root/"rove_observation"
    pkg.mkdir(parents=True)
    for name, pin in FILES.items():
        if name == "rove_receipts_v1.py":
            data = (ROOT/"tools"/name).read_bytes()
        else:
            data = (work/"kit"/pkg.name/name).read_bytes()
            require(data == (second/pkg.name/name).read_bytes(), "reader difference")
        require(digest(data) == pin, "source changed")
        if name != "rove_receipts_v1.py":
            save(pkg/name, data)
    save(root/"room.rn1", original["room.rn1"])
    for op, mode in enumerate(("request","cancel","late","lost"), 2):
        case = root/str(op)
        shutil.copytree(source, case/"source")
        key = prepare(case, op)
        ack = child(record, (case,key,100+op,mode), {"request":73,"lost":74}.get(mode,0))
        if ack:
            save(case/"ack", ack)
    before = tree(root)
    rejected = int(run(*PY, "-c", LEGACY, cwd=root))
    require(tree(root) == before, "legacy mutation")
    shutil.copyfile(ROOT/"tools/rove_receipts_v1.py", pkg/"rove_receipts_v1.py")
    shutil.copyfile(ROOT/"evidence/room-model-before.jsonl", root/"before.jsonl")
    require({n:digest(b) for n,b in snapshot(pkg).items()} == FILES, "dependency set")
    frozen = tree(root)
    bad = json.loads(run(*PY, "-c", BAD, cwd=root))
    cases = json.loads(run(*PY, "-c", CHECK, cwd=root))
    require(tree(root) == frozen and snapshot(source) == original, "mutation")
    print(json.dumps(dict(platform=sys.platform, python=sys.version.split()[0], files=FILES,
                          archive=PIN, oldRows=12, oldReaderRejected=rejected, rejected=bad,
                          cases=cases, unchanged=True), separators=(",", ":")))


if __name__ == "__main__":
    require(__debug__ and Path.cwd()==ROOT, "checkout root without -O")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        review(Path(tmp))
