# SPDX-License-Identifier: MIT
"""Persist real Gate transitions and review in an independent preview.1 reader."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"examples"))
from room_supervisor_review import fixture, prepare, PIN, child, run, PY, snapshot, require, tree
from room_commit_review import save, encode, digest
from room_read_cut import Gate
from room_managed import load
from tools.rove_receipts_v1 import cancellation_request


def record(folder, key, cid, mode, pipe):
    gate = Gate()
    gate.activate(key[:2], load((folder.parent/"room.rn1").read_bytes()))
    ticket = gate.grant("A", key[:2])
    op = key[-1]
    request = cancellation_request(key, cid, PIN)

    def pause():
        require(gate.request_cancel(ticket, op) == "requested", "request")
        save(folder/"request", request)
        if mode == "request":
            os._exit(73)
        if mode != "late":
            require(gate.cancel(ticket, op) == "cancelled", "cancel")

    status, rows = gate.read("A", ticket, pause, op)
    versions = gate.versions[ticket, op]
    link = None
    if status == "history":
        require(gate.cancel(ticket, op) == "terminal", "late")
        body = encode(["result/1", key, PIN, rows])
        commit = encode(["commit/1", key, digest(body), versions])
        save(folder/"body", body)
        save(folder/"commit", commit)
        link = digest(commit)
    else:
        require(status == "cancelled" and not rows, "cancelled read")
    decision = encode(["cancel-decision/1", digest(request), versions, link])
    save(folder/"decision", decision)
    if mode == "lost":
        os._exit(74)
    pipe.send_bytes(encode(["cancel-ack/1", digest(decision), "too-late" if link else "cancelled"]))


CHECK = r"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from rove_observation import rove_receipts_v1 as sdk
from rove_observation.rove_node import history
raw = Path("room.rn1").read_bytes()
assert len(list(history(raw.splitlines(True)))) == 12
reports = []
for op, expected in enumerate([("unknown","unknown","requested"), ("cancelled","cancelled","confirmed"),
                               ("committed","too-late","confirmed"), ("cancelled","unknown","missing")], 2):
    folder = Path(str(op))
    _, pin, (sid, stamp, reader, epoch, selected) = json.loads((folder/"intent").read_bytes())
    assert selected == op
    key = sid, tuple(stamp), reader, epoch, op
    files = {n:(folder/n).read_bytes() if (folder/n).exists() else b""
             for n in ("request","decision","ack","body","commit")}
    def check(k=key, cid=100+op, **changes):
        return sdk.verify_cancel(k, cid, pin, raw, **{**files, **changes})
    outcome = check()
    assert outcome == expected
    assert check(cid=999).audit == check(k=key[:-1]+(9,)).audit == "unknown"
    for n, data in files.items():
        if data:
            for bad in (b"", data[:-1], data.replace(b"/1",b"/9",1)):
                result = check(**{n:bad})
                assert result.caller == "unknown"
                if n != "ack":
                    assert result.audit == "unknown"
    if op == 4:
        assert check(ack=Path("3/ack").read_bytes()).caller == "unknown"
        assert check(decision=Path("3/decision").read_bytes()).audit == "unknown"
    reports.append([op,100+op,*outcome,sum(map(len,files.values()))])
print(json.dumps(reports))
"""


def review(work):
    source, original = fixture(work)
    folder = work/"isolated"
    pkg = folder/"rove_observation"
    shutil.copytree(work/"kit"/"rove_observation", pkg)
    shutil.copyfile(ROOT/"tools/rove_receipts_v1.py", pkg/"rove_receipts_v1.py")
    shutil.copyfile(source/"room.rn1", folder/"room.rn1")
    for op, mode in enumerate(("request","cancel","late","lost"), 2):
        case = folder/str(op)
        shutil.copytree(source, case/"source")
        key = prepare(case, op)
        reply = child(record, (case, key, 100+op, mode), {"request":73,"lost":74}.get(mode,0))
        if reply:
            save(case/"ack", reply)
        require(snapshot(case/"source") == original, "source")
    before = tree(folder)
    reports = json.loads(run(*PY, "-c", CHECK, cwd=folder))
    require(before == tree(folder) and snapshot(source) == original, "mutation")
    print(json.dumps(dict(platform=sys.platform, archive=PIN, cases=reports, unchanged=True,
                          retry=False), separators=(",", ":")))


if __name__ == "__main__":
    require(__debug__ and Path.cwd()==ROOT, "checkout root without -O")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        review(Path(tmp))
