# SPDX-License-Identifier: MIT
"""Independent cold readers, old RN1, and stopped RPE1 sessions."""
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]


def main():
    sys.path.insert(0,str(ROOT/"tests"))
    import room_profile as base
    base.main()
    kit=base.KIT
    for name in ("room_changes.py","room_ledger.py"):
        shutil.copyfile(ROOT/"examples"/name,kit/"examples"/name)
    shutil.copyfile(__file__,kit/"tests/room_ledger.py")
    print(base.run(base.PY+[kit/"tests/room_ledger.py","verify"]).decode().strip())
    with ZipFile(ROOT/"build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip") as z:
        assert all((kit/n).read_bytes()==z.read(n) for n in z.namelist())


def verify():
    import subprocess
    sys.path.insert(0,str(ROOT/"examples"))
    import room_ledger as journal
    assert Path(journal.rn.__file__).resolve()==ROOT/"rove_observation/rove_node.py"
    def read(*args,exit=0):
        reply=subprocess.run([sys.executable,"-I","-B","-S",ROOT/"examples/room_ledger.py",*args],
                             capture_output=True,timeout=40)
        assert reply.returncode==exit,(reply.stdout[-400:],reply.stderr[-400:])
        return [json.loads(s) for s in reply.stdout.splitlines()]
    def snapshot(folder):
        return {file.name:file.read_bytes() for file in folder.iterdir()}
    initial,first=read("record")
    sid=initial["session"]
    old=journal.folder(sid)
    saved=snapshot(old)
    assert initial["initial"]==[100,8] and first["values"]==[12,9]
    assert first["head"]==3 and first["revision"]==13 and not first["current"]
    assert [e["delivery"] for e in first["events"]]==["live","history","history"]
    assert [e["revision"] for e in first["events"]]==[1,5,6]
    assert read("inspect",sid,"--pin",first["pin"])==[first]
    assert snapshot(old)==saved
    initial2,second=read("restore-demo",sid,"--pin",first["pin"])
    assert initial2["session"]!=sid and initial2["initial"]==[100,8]
    assert second["head"]==1 and second["values"]==[12,9] and second["revision"]==9
    assert read("inspect",second["session"])==[second]
    assert read("restore-demo",sid,"--pin",second["pin"],exit=2)[0]["reason"]=="pin_mismatch"
    new=journal.folder(second["session"])
    for f,expected in [(old,[10,22,34,46,58,70]),(new,[12,24,36,48,60,72])]:
        rows=list(journal.rn.history((f/"room.rn1").read_bytes().splitlines(True)))
        assert [r["capture"]//1000000 for r in rows]==expected
        assert all(r["event"]=="history" for r in rows)
    # Mutate disposable replicas only, under a separate fixed test root.
    original=journal.BASE
    faults=[]
    for case in ("missing","truncated","foreign","wrong_archive","seal","unclosed","version","pair","overlap"):
        journal.BASE=ROOT/"build"/case
        replica=journal.folder(sid)
        replica.mkdir(parents=True)
        for name,raw in saved.items():
            if name=="05.json":
                if case=="missing":
                    continue
                if case=="truncated":
                    raw=raw[:-8]
                if case=="version":
                    raw=raw.replace(b"RPJ1",b"RPJ2")
                if case=="pair":
                    raw=raw.replace(b'"after":[12,9]',b'"after":[12,8]')
            if case=="foreign" and name=="01.json":
                raw=(new/name).read_bytes()
            if name=="sealed":
                if case=="unclosed":
                    continue
                if case=="seal":
                    raw=raw[:-1]
            if name=="room.rn1" and case=="wrong_archive":
                raw=(new/name).read_bytes()
            (replica/name).write_bytes(raw)
        if case=="overlap":
            (replica/"06.json").write_bytes(saved["05.json"])
        before=snapshot(replica)
        try:
            journal.inspect(sid)
        except (ValueError,KeyError):
            faults.append(case)
        else:
            raise AssertionError(case)
        assert before==snapshot(replica)
    journal.BASE=original
    for mode in ("evicted","unknown_reply"):
        before=set(original.iterdir())
        try:
            asyncio.run(asyncio.wait_for(journal.record(miss=9,interrupt=mode=="unknown_reply"),25))
        except ValueError as exc:
            assert str(exc)==mode
        else:
            raise AssertionError(mode)
        folder,=set(original.iterdir())-before
        assert not (folder/"sealed").exists()
        failure,=read("inspect",folder.name,exit=2)
        assert failure==dict(scope="unknown",reason=mode,retry=False)
    assert snapshot(old)==saved
    print(json.dumps(dict(platform=sys.platform,format="RPJ1",head=first["head"],
          revisions=[first["revision"],second["revision"]],newHead=second["head"],
          archiveBytes=len(saved["room.rn1"]),totalBytes=sum(map(len,saved.values())),
          oldReaderSamples=[6,6],unchanged=True,rejected=faults,stopped=["evicted","unknown_reply"],
          archiveSha=sha256(saved["room.rn1"]).hexdigest()),separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if len(sys.argv)==1:
        main()
    elif sys.argv[1:]==["verify"]:
        verify()
