# SPDX-License-Identifier: MIT
"""Run current candidate and frozen H4 from separate import roots."""
from pathlib import Path
import hashlib
import json
import os
import subprocess as sp
import sys
import tempfile
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from window import PIN, PY, fixture


def test(root, package, pin, old):
    kit = root/"candidate"
    assert hashlib.sha256(package.read_bytes()).hexdigest()==pin
    with zipfile.ZipFile(package) as z:
        z.extractall(kit)
    exe = old/("room-pull.exe" if os.name=="nt" else "room-pull")
    sys.path.insert(0,str(old))
    import rove_sdk as h4
    assert Path(h4.__file__).resolve().parent==old/"rove_sdk"
    source = root/"source.rvr"
    source.write_bytes(fixture())
    frozen, migrated = root/"old.rcp", root/"new.rcp"
    snapshot = h4.Snapshot.open(source,PIN)
    with snapshot.progress("lab",frozen,create=True) as r:
        r.connect(exe,1,snapshot=True)
        for i in range(4):
            assert r.confirm(r.next()).sequence==i+1
        pending = r.next()
        old_key = r.receipt(5).key
    before = frozen.read_bytes()
    prefix = PY+[str(kit/"run.py"),"history",str(source),PIN,"lab"]
    a = prefix+["alice",str(migrated)]
    b = prefix+["bob",str(root/"bob.rcp")]
    def call(args):
        return [json.loads(row) for row in sp.check_output(args,timeout=45).splitlines()]
    mapping = call(a+["migrate",str(frozen),hashlib.sha256(before).hexdigest()])[0]
    assert old_key == mapping["old_identity"]+"/5" and mapping["unknown"]==5
    read = ["read",str(exe),"2","--limit","126"]
    rejected = sp.run(a+read,capture_output=True,timeout=30)
    assert rejected.returncode and not rejected.stdout
    assert b"unknown_requires_explicit_retry" in rejected.stderr
    assert call(a+["status"])[0]["unknown"]==5
    with sp.Popen(a+read+["--retry-unknown"],stdout=sp.PIPE) as resumed:
        bob = call(b+["read",str(exe),"1","--limit","130","--create","--whole"])
        data,_ = resumed.communicate(timeout=45)
        assert resumed.returncode==0
    alice = [json.loads(row) for row in data.splitlines()]
    assert alice[-1]["identity"]==mapping["new_identity"]!=bob[-1]["identity"]
    assert alice[-1]["confirmed"]==bob[-1]["confirmed"]==130
    assert alice[-1]["blocks"]==3 and bob[-1]["blocks"]==1
    assert [i["sample"] for i in alice[:-1]] == [i["sample"] for i in bob[4:-1]]
    assert alice[0]["sample"]["sequence"]==pending.sample.sequence==5
    with snapshot.progress(mapping["h4_source"],migrated) as r:
        assert r.receipt(5).key == mapping["new_identity"]+"/5"
        r.connect(exe,3,snapshot=True)
        assert r.confirm(r.next()).sequence==131
    assert call(a+["status"])[0]["confirmed"]==131
    assert frozen.read_bytes()==before and source.read_bytes()==fixture()
    print(json.dumps(dict(platform=sys.platform,package=pin,migration=mapping,
                          alice=alice[-1],bob=bob[-1],implicit_retry="rejected",rollback=131)))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir="build/scan") as work:
        test(Path(work).resolve(),Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]).resolve())
