# SPDX-License-Identifier: MIT
"""Run against an already extracted and compiled H4 source preview."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import time
import zlib


def block(body):
    return body + struct.pack("<I", zlib.crc32(body))


def fixture():
    tag = b"ROVE\x01\0\x01\x00\x30\0\0\0"
    return block(struct.pack("<4sII", b"RVR1", 48, 4096)) + b"".join(
        block(struct.pack("<12sQQdd", tag, i, i*10000000, 20+(i%20)/10, 0.0))
        for i in range(1, 4097))


def consume(kit, root, digest, name, gen, count, action):
    start = time.perf_counter_ns()
    sys.path.insert(0, str(kit))
    import rove_sdk
    assert Path(rove_sdk.__file__).resolve().parent == kit/"rove_sdk"
    exe = kit/("room-pull.exe" if sys.platform == "win32" else "room-pull")
    snap = rove_sdk.Snapshot.open(root/"fixed.rvr", digest)
    with snap.progress("fixed", root/(name+".rcp"), create=gen == 1) as r:
        before = r.status()
        if action == "retry":
            assert before["unknown"] == 5
            try:
                r.connect(exe, gen, snapshot=True)
            except ValueError as exc:
                assert str(exc) == "unknown_requires_explicit_retry"
            else:
                raise AssertionError("implicit replay")
            assert r.status() == before
        r.connect(exe, gen, snapshot=True, retry_unknown=action == "retry")
        ready = time.perf_counter_ns()-start
        seq = []
        for j in range(count):
            item = r.next()
            seq.append(item.sample.sequence)
            if action != "interrupt" or j != count-1:
                r.confirm(item)
        status = r.status()
        assert status["snapshot_B"] == len(snap.raw) == status["echo_B"]-4
        status["logical_B"] = sum(v for k,v in status.items() if k.endswith("_B"))
        status.update(ready_ns=ready, seq=seq, journal=name, action=action)
        print(json.dumps(status))


def test(kit):
    with tempfile.TemporaryDirectory(dir="build/seal") as work:
        path = Path(work)/"fixed.rvr"
        path.write_bytes(fixture())
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        rows = []
        for name, gen, count, action in [("a",1,8,"normal"), ("b",1,5,"interrupt"),
                                         ("b",2,4,"retry")]:
            start = time.perf_counter_ns()
            output = subprocess.check_output([sys.executable,"-I","-B",__file__,str(kit),
                work,digest,name,str(gen),str(count),action],timeout=60)
            row = json.loads(output)
            row.update(process_ns=time.perf_counter_ns()-start, report_B=len(output))
            rows.append(row)
        assert [r["confirmed"] for r in rows] == [8,4,8]
        assert [r["unknown"] for r in rows] == [None,5,None]
        assert rows[0]["seq"] == list(range(1,9))
        assert rows[1]["seq"]+rows[2]["seq"] == [1,2,3,4,5,5,6,7,8]
        assert path.read_bytes() == fixture()
        print(json.dumps(dict(platform=sys.platform,sha256=digest,runs=rows)))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if len(sys.argv)==2:
        test(Path(sys.argv[1]).resolve())
    else:
        _, kit, root, digest, name, gen, count, action = sys.argv
        consume(Path(kit),Path(root),digest,name,int(gen),int(count),action)
