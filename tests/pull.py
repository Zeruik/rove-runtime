# SPDX-License-Identifier: MIT
"""Cross-process synthetic acceptance. All children local, fixed, and short lived."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
import rove_pull as sdk
from rove_reader import replay


def reject(fn, *args):
    try:
        fn(*args)
    except (ValueError, BrokenPipeError) as exc:
        return str(exc)
    raise AssertionError("expected rejection")


def fault_source(mode):
    q = sys.stdin.buffer.read(24)
    if mode == "torn":
        sys.stdout.buffer.write(q[:11])
        return
    n = int.from_bytes(q[16:20],"little")
    if mode == "generation":
        q = sdk.credit(1,n)
    if mode == "unsolicited":
        q = sdk.credit(2,n+1)
    body = struct.pack("<4sBBBBIQQdd", b"ROVE",1,0,1,0,48,n,n*100000000,23,
                       0.05 if mode=="variance" else 0.04)
    data = q+body+struct.pack("<I",zlib.crc32(body))
    for b in data:
        sys.stdout.buffer.write(bytes([b]))
        sys.stdout.buffer.flush()


def attempts(exe, raw):
    r = sdk.Reader(raw)
    r.connect(exe,1)
    for _ in range(6):
        r.confirm(r.next())
    old = r.next()
    reject(r.next)
    assert r.sent == 7*24
    r.close()
    reject(r.confirm,old)
    reject(r.connect,exe,1)
    assert r.confirmed == 6
    r.connect(exe,2)
    current = r.next()
    assert current.sample == old.sample and current is not old
    reject(r.confirm,old)
    r.confirm(current)
    reject(r.confirm,current)
    r.close()
    assert r.confirmed == 7
    # A new reader has no transferable confirmation or inherited checkpoint.
    new = sdk.Reader(raw)
    reject(new.confirm,current)
    assert new.confirmed == 0
    return dict(cursor=r.confirmed, sent=r.sent, received=r.received)


def inject(exe, raw, mode):
    r = sdk.Reader(raw)
    r.connect(exe,1)
    for _ in range(7):
        r.confirm(r.next())
    r.close()
    real = subprocess.Popen
    def child(argv, **kwargs):
        return real([sys.executable,"-I","-B",__file__,"--child",mode],**kwargs)
    with patch.object(subprocess,"Popen",child):
        r.connect(exe,2)
    if mode == "fragment":
        item = r.next()
        assert item.sample.sequence == 8
        r.confirm(item)
        r.close()
        reason = "accepted"
    else:
        reason = reject(r.next)
        assert reason == dict(variance="archive_mismatch",generation="endpoint",
                              unsolicited="endpoint",torn="short_reply")[mode]
        assert r.confirmed == 7
        reject(r.connect,exe,2)
        r.connect(exe,3)
        r.confirm(r.next())
        r.close()
    assert r.confirmed == 8
    return dict(reason=reason, confirmed=r.confirmed, sent=r.sent, received=r.received)


def main(exe):
    raw = sdk.fixture(exe,"archive")
    baseline = json.loads((ROOT/"evidence/handoff.json").read_text(encoding="utf8"))
    assert hashlib.sha256(raw).hexdigest() == baseline["files"]["room.rvr"]
    for bad in (sdk.credit(1,2),sdk.credit(2,1),sdk.credit(1,1)[:-1],b"RQP2"+sdk.credit(1,1)[4:]):
        reply = subprocess.run([str(exe),"pull","1","0"],input=bad,capture_output=True,timeout=5)
        assert reply.returncode == 2 and not reply.stdout
    evidence = dict(platform=sys.platform, schema="RQP1/1.0", archive=baseline["files"]["room.rvr"],
                    cancellation=attempts(exe,raw), faults={}, runs=[])
    for mode in ("fragment","torn","generation","unsolicited","variance"):
        evidence["faults"][mode] = inject(exe,raw,mode)
    # No partial transcript, even with a valid archive.
    control = sdk.fixture(exe,"events","gap")
    values = sdk.fixture(exe,"copies","gap")
    def read(buf, gen):
        return replay(raw,buf,values,generation=gen,allow_hints=True)
    reject(read,control[:-72],1)
    reject(read,control,2)
    timeline = read(control,1)
    assert timeline.at(307999999)[2] and not timeline.at(308000000)[2]
    assert timeline.at(308000000)[1].sequence == 1
    assert timeline.at(808000000)[1].sequence == 8
    assert timeline.at(1907999999)[1].sequence == 16
    assert timeline.at(1908000000) == ("cancelled",None,None)
    for policy,at,total in (("off",0,2896),("hold",0,3760),("velocity",0,4048),("gap",7,4144)):
        r = sdk.demo(exe,policy,at)
        assert r["confirmed"] == 20 and r["total_B"] == total
        assert [n for g,n,a,b,c in r["attempts"] if c is not None] == list(range(1,21))
        assert [n for g,n,a,b,c in r["attempts"] if c is None] == ([7] if at else [])
        assert all(0 <= a <= b and (c is None or c>=b) for g,n,a,b,c in r["attempts"])
        if policy != "off":
            assert (r["before_close"],r["after_close"]) == ("available","cancelled")
        if policy == "gap":
            assert [e[0] for e in r["history"] if e[0] in ("invalidate","correction")] == [
                "invalidate","correction"]
            assert ["correction",7,808000000,2.0] in r["history"]
        evidence["runs"].append(r)
    print(json.dumps(evidence,separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if sys.argv[1]=="--child":
        fault_source(sys.argv[2])
    else:
        main(Path(sys.argv[1]).resolve(strict=True))
