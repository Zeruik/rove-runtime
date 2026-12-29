# SPDX-License-Identifier: MIT
"""Isolated cold inspector and supervisor-retained references. No remote witness."""
import asyncio
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/"tests"))
from receipt_restart import source, put
from tools import receipt_journal as j
from tools.receipt_witness import Snapshot, assess, checkpoint


def inspect():
    root = Path.cwd()
    assert root.parent.parent == ROOT/"build" and root.parent.name.startswith("rdw-")
    request = json.load(sys.stdin)
    scope = tuple(request["scope"])
    stamp = bytes.fromhex(request["digest"]) if request["digest"] else None
    replica = Snapshot(*(bytes.fromhex(x) for x in request["replica"])) if request["replica"] else None
    progress = root/"progress"
    result = assess(Snapshot.read(root),(root/"room.rn1").read_bytes(),scope,
                    same_disk=progress.read_bytes() if progress.exists() else None,
                    independent=stamp,replica=replica)
    print(json.dumps(result))


def fixture(base):
    raw,binding,events = asyncio.run(source(False))
    scope = (binding[0],"a"*32,*binding[2:])
    packets = []
    for e in events:
        # Synthetic binding and deterministic elapsed ticks, never latency measurements.
        e["session"] = scope[1]
        packets.append([len(packets)+1,e])
        if e["event"]=="observation":
            packets.append([len(packets)+1,dict(schema="RDR1",event="processed",
                           session=scope[1],reader="desk",generation=1,kind=1,seq=e["seq"])])
    folder = base/"writer"
    folder.mkdir()
    writer = j.Writer(folder,raw,scope)
    try:
        for i,p in enumerate(packets,1):
            writer.append(p)
            if i==3:  # second delivered, no second processing receipt yet
                early = Snapshot.read(folder)
                early_mark = checkpoint(early,raw,scope)
    finally:
        writer.close()
    final = Snapshot.read(folder)
    mark = checkpoint(final,raw,scope)
    assert final.data.startswith(early.data) and final.marks.startswith(early.marks)
    assert early.validate(raw,scope)["facts"][2]["processing"]=="unknown"
    assert final.validate(raw,scope)["facts"][2]["processing"]=="confirmed"
    # A valid but different timeline for the same scope. This is not a prefix.
    branch = base/"branch_source"
    branch.mkdir()
    writer = j.Writer(branch,raw,scope)
    try:
        for ns,e in packets[:3]:
            writer.append([ns+1,e])
    finally:
        writer.close()
    return raw,scope,early,early_mark,final,mark,Snapshot.read(branch)


def run(base):
    raw,scope,early,old,final,mark,branch = fixture(base)
    cases = {}

    def cold(name, snap, disk=None, digest=None, replica=None):
        folder = base/name
        folder.mkdir()
        for file,data in (("room.rn1",raw),("events",snap.data),("marks",snap.marks),("progress",disk)):
            if data is not None:
                put(folder/file,data)
        # The parent models a separate custodian only for the injected disk fault.
        msg = dict(scope=scope,digest=digest.hex() if digest else None,
                   replica=[replica.data.hex(),replica.marks.hex()] if replica else None)
        before = {p.name:p.read_bytes() for p in folder.iterdir()}
        result = subprocess.run([sys.executable,"-I","-B","-S",str(Path(__file__).resolve()),"inspect"],
                                input=j.encode(msg),capture_output=True,cwd=folder,timeout=15,check=True)
        assert before == {p.name:p.read_bytes() for p in folder.iterdir()}
        r = cases[name] = json.loads(result.stdout)
        assert r["current"]=="unknown" and r["retry"] is False
        return r

    assert cold("restart",final,mark,mark,final)["at_checkpoint"]=="matching_committed_events"
    assert cold("digest_only",final,None,mark)["at_checkpoint"]=="matching_committed_events"
    assert cold("replica_only",final,None,None,final)["at_checkpoint"]=="matching_committed_events"
    assert cold("no_witness",final)["at_checkpoint"]=="unknown"
    assert cold("disk_only",final,mark)["at_checkpoint"]=="unknown"
    stopped = cold("early_stop",early,old)
    reverted = Snapshot(final.data[:len(early.data)],final.marks[:len(early.marks)])
    assert reverted == early
    assert cold("joint_rollback",reverted,old)==stopped and stopped["same_disk"]=="equal"
    assert cold("disk_preserved",reverted,mark)["same_disk"]=="shorter_than_reference"
    r = cold("retained",reverted,old,mark,final)
    assert (r["independent"],r["replica"])==("shorter_than_reference","older_prefix")
    r = cold("branch",branch,None,mark,final)
    assert (r["independent"],r["replica"])==("shorter_than_reference","conflict")
    assert cold("same_count",branch,None,old,early)["independent"]=="conflict"
    assert cold("stale_digest",final,mark,old)["independent"]=="extension_unwitnessed"
    assert cold("stale_both",early,old,old,early)["at_checkpoint"]=="matching_committed_events"
    assert cold("disagreement",early,old,old,final)["at_checkpoint"]=="unresolved"
    assert cold("bad_stamp",final,None,mark[:-1])["independent"]=="invalid"
    assert cold("other_scope",final,None,mark[:4]+bytes(32)+mark[36:])["independent"]=="wrong_scope"
    bad = Snapshot(final.data[:-1],final.marks)
    assert cold("truncated_data",bad,mark,mark,final)["reason"]=="truncated_data"
    assert cold("bad_replica",final,None,mark,bad)["at_checkpoint"]=="unresolved"
    assert cold("truncated_marker",Snapshot(final.data,final.marks[:-1]),mark,mark)["reason"]=="truncated_marker"
    tail = Snapshot(final.data,early.marks)
    r = cold("tail",tail,old,old)
    assert r["local"]=="uncommitted_tail" and r["at_checkpoint"]=="unknown"
    try:
        checkpoint(tail,raw,scope)
    except ValueError as exc:
        assert str(exc)=="uncommitted_tail"
    else:
        raise AssertionError("tail accepted")
    return dict(platform=sys.platform,archive=len(raw),stamp_bytes=len(mark),
                replica_bytes=len(final.data)+len(final.marks),cases=cases)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if sys.argv[1:]==["inspect"]:
        inspect()
    else:
        with tempfile.TemporaryDirectory(dir=ROOT/"build",prefix="rdw-") as tmp:
            print(json.dumps(run(Path(tmp)),separators=(",",":")))
