# SPDX-License-Identifier: MIT
"""Second application, built only against an extracted local SDK."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess as sp
import sys
from unittest.mock import patch
import zlib

HERE=Path(__file__).resolve().parents[1]
KNOWN="5eec10e9e0a44c155dafd8523025a9a6a8d7ac167755bc901681a09db1789fb6"


def reject(call,expected):
    try:
        call()
    except ValueError as err:
        assert str(err)==expected
        return
    raise AssertionError("unexpected acceptance")


def main(target):
    kit=target/"独立 SDK"
    sys.path.insert(0,str(kit))
    import rove_sdk as api
    assert Path(api.__file__).resolve().parent==kit/"rove_sdk"
    exe=kit/("room-pull.exe" if os.name=="nt" else "room-pull")
    lesson=target/("lesson.exe" if os.name=="nt" else "lesson")
    sp.run(["g++","-std=c++17","-O1","-Wall","-Wextra","-Werror","-I",str(kit/"include"),
            str(HERE/"examples/lesson.cpp"),"-o",str(lesson)],cwd=target,check=True,timeout=90)
    logs=[sp.check_output([lesson,mode],cwd=target,timeout=10).decode().strip()
          for mode in ("record","replay")]
    assert logs[0].split()[1:]==logs[1].split()[1:] and "delivered=30" in logs[0]
    archive=target/"lesson-data/temperature.rvr"
    snap=api.Snapshot.open(archive,KNOWN)
    # Replace a disposable COPY after verification, never the original.
    temp=target/"copy.rvr"
    with temp.open("xb") as out:
        out.write(snap.raw)
    pinned=api.Snapshot.open(temp,KNOWN)
    temp.write_bytes((target/"room/room.rvr").read_bytes())
    reject(lambda: api.Snapshot.open(temp,KNOWN),"archive_digest")
    j=target/"pin.rcp"
    with pinned.progress("lesson",j,create=True) as r:
        r.connect(exe,1,snapshot=True)
        item=r.next()
        assert item.sample==api.recording(snap.raw)[0]
    with snap.progress("lesson",j) as r:
        assert r.receipt(1).state=="unknown"
        reject(lambda:r.connect(exe,2,snapshot=True),"unknown_requires_explicit_retry")
        r.connect(exe,2,snapshot=True,retry_unknown=True)
        retried=r.next()
        assert retried.sample==item.sample
        reject(lambda:r.confirm(item),"invalid_receipt")
        r.confirm(retried)
    # Byte-valid but different echo. The owner must issue no credit.
    spawn=sp.Popen
    def child(args,**kwargs):
        return spawn([sys.executable,"-I","-B",__file__,"--echo",str(len(snap.raw))],**kwargs)
    bad=target/"bad.rcp"
    with snap.progress("lesson",bad,create=True) as r:
        with patch("subprocess.Popen",child):
            reject(lambda:r.connect(exe,1,snapshot=True),"snapshot_mismatch")
        status=r.status()
        assert status["credit_B"]==status["confirmed"]==0 and status["unknown"] is None
    with snap.progress("lesson",bad) as r:
        assert r.receipt(1).state=="not_delivered"
    # Unchanged RQP1 mode on the newly built producer.
    legacy=api.Reader(temp.read_bytes())
    legacy.connect(exe,1)
    try:
        while (item:=legacy.next()) is not None:
            legacy.confirm(item)
    finally:
        legacy.close()
    assert legacy.confirmed==20 and legacy.uploaded==legacy.echoed==0
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==KNOWN
    print(json.dumps(dict(platform=sys.platform,lesson=logs,legacy_confirmed=legacy.confirmed,
                          digest=KNOWN,pinned_sequence=retried.sample.sequence,
                          before_credit=status,explicit_retry=True)))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if sys.argv[1]=="--echo":
        raw=sys.stdin.buffer.read(int(sys.argv[2]))
        body=raw[-48:-12]+struct.pack("<d",0.05)
        sys.stdout.buffer.write(b"RSX1"+raw[:-48]+body+struct.pack("<I",zlib.crc32(body)))
    else:
        main(Path(sys.argv[1]).resolve(strict=True))
