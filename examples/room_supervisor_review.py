# SPDX-License-Identifier: MIT
"""Offline recovery after both a Room history worker and its supervisor exit."""
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from room_commit_review import (ROOT, KIT, PIN, EXT, PY, child, writer, classify,
                                run, unpack, snapshot, encode, digest, load, require)
from examples.room_owner import create, load as bounded

UNKNOWN = ("unknown", "unknown")


def prepare(folder, op):
    # Only the original supervisor chooses the two session keys.
    seal = bounded(folder/"source"/"sealed")
    sid = json.loads(seal)[1]
    key = (sid, (digest(seal), uuid4().hex, uuid4().hex), "A", 1, op)
    request = encode(["request/1", PIN, key])
    create(folder/"intent", request)
    create(folder/"source-pin", digest(request).encode("ascii"))
    return key


def start(folder, op, cut, exit_code, channel):
    key = prepare(folder, op)
    reply = child(writer, (folder/"results", folder/"source"/"room.rn1", key, cut), exit_code)
    if reply:
        create(folder/"results"/"ack", reply)
    os._exit(81)


def resolve(raw, seal, intent, anchor):
    # No identity fallback from result files or the launcher.
    if digest(raw) != PIN or digest(intent).encode("ascii") != anchor:
        return None
    try:
        schema, sid, revision, head, chain, archive = json.loads(seal)
        version, source, key = json.loads(intent)
        selected, (stamp, owner, reader), name, epoch, op = key
        if not all(isinstance(x, str) and re.fullmatch("[0-9a-f]{32}", x)
                   for x in (sid, owner, reader)):
            return None
        if (schema, revision, head, archive) != ("RPJ1", 12, 2, PIN):
            return None
        if type(op) is not int or op not in (2, 3, 4):
            return None
        expected = (sid, (digest(seal), owner, reader), "A", 1, op)
        return expected if intent == encode(["request/1", PIN, expected]) else None
    except (ValueError, TypeError):
        return None


def evidence(folder):
    paths = ("source/room.rn1", "source/sealed", "intent", "source-pin",
             "results/body", "results/commit", "results/ack")
    return tuple(bounded(folder/n) if (folder/n).is_file() else b"" for n in paths)


def audit_view(folder, new_owner, between=lambda: None):
    # Two bounded observations, never a retry loop. Caller must select again on change.
    try:
        first = evidence(folder)
        between()
        second = evidence(folder)
    except (OSError, ValueError):
        return None, *UNKNOWN
    if first != second:
        return None, "reselect", "unknown"
    raw, seal, intent, anchor, *files = first
    key = resolve(raw, seal, intent, anchor)
    if key is None:
        return None, *UNKNOWN
    rows = load(raw)
    for args in ((raw,seal,b"",anchor), (raw,seal,intent,b""), (raw,seal[:-1],intent,anchor),
                 (raw[:-1],seal,intent,anchor), (raw,seal,intent[:-1],anchor)):
        require(resolve(*args) is None, "missing or changed origin")
    sid, (stamp, owner, reader), name, epoch, op = key
    new_reader = uuid4().hex
    for a, b in ((new_owner, reader), (owner, new_reader), (new_owner, new_reader)):
        require(classify((sid, (stamp,a,b), name,epoch,op), rows, *files) == UNKNOWN, "session reuse")
    return op, *classify(key, rows, *files)


def inspect(folder, new_owner, channel):
    channel.send_bytes(encode(audit_view(folder, new_owner)))


def reopen(folder, channel):
    # No old key, session, result expectation or dispatch function passed to this process.
    channel.send_bytes(child(inspect, (folder, uuid4().hex), 0))


def tree(folder):
    return {p.relative_to(folder):p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def fixture(work):
    # Generate the unchanged preview.1 fixture using the same isolated CLI as the worker review.
    kit = work/"kit"
    unpack(ROOT/"build/room-kit-1.0.0-preview.1/rove-room-sdk-1.0.0-preview.1.zip", KIT, kit)
    run("g++", "-std=c++17", "-O2", "-Iinclude", "examples/room_profile.cpp",
        "-o", "profile"+EXT, cwd=kit)
    def cli(*args):
        return json.loads(run(*PY, "examples/room_cli.py", *args, cwd=kit))
    info = cli("run", "--history", "--change", "20", "9")
    sid, seal = info["session"], info["history"]["pin"]
    meta = cli("inspect", sid, "--pin", seal)
    require(meta["samples"] == 12 and meta["current"] is False, "history")
    source = kit/"build/profile-history"/sid
    original = snapshot(source)
    require(digest(original["sealed"]) == seal and digest(original["room.rn1"]) == PIN, "pins")
    return source, original


def review(work):
    source, original = fixture(work)
    reports = []
    for op, (cut, code, expected) in enumerate([
        ("confirmed", 0, ["committed", "history"]),
        ("before", 71, ["unknown", "unknown"]),
        ("lost", 72, ["committed", "unknown"])], 2):
        folder = work/cut
        folder.mkdir()
        shutil.copytree(source, folder/"source")
        (folder/"results").mkdir()
        require(not child(start, (folder, op, cut, code), 81), "unexpected supervisor response")
        before = tree(folder)
        outcome = json.loads(child(reopen, (folder,), 0))
        require(outcome == [op, *expected], "recovery")
        require(tree(folder) == before and snapshot(folder/"source") == original
                and snapshot(source) == original, "recovery changed evidence")
        reports.append(dict(operation=outcome[0], supervisorExit=81, workerExit=code,
                            audit=outcome[1], caller=outcome[2], intentBytes=len(before[Path("intent")]),
                            pinBytes=len(before[Path("source-pin")]),
                            resultBytes=sum(len(v) for k,v in before.items() if k.parts[0]=="results")))
    print(json.dumps(dict(platform=sys.platform, archive=PIN, cases=reports,
                          unchanged=True, retry=False), separators=(",", ":")))


if __name__ == "__main__":
    require(__debug__ and Path.cwd() == ROOT, "checkout root without -O")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as directory:
        review(Path(directory))
