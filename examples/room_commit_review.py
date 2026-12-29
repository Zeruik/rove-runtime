# SPDX-License-Identifier: MIT
"""Three local process exits. Only disposable synthetic history, no live endpoints."""
from hashlib import sha256
import json
import multiprocessing as mp
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/"tests")]
from room_managed import PIN, load
from room_read_cut import Gate, OperationBook, require
from room_hosted import PY, run
from room_kit import PIN as KIT
from observation_package import unpack, EXT


def encode(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(data):
    return sha256(data).hexdigest()


def save(path, data):
    with path.open("xb") as stream:
        require(stream.write(data) == len(data), "short write")
        stream.flush()
        os.fsync(stream.fileno())


def writer(folder, archive, identity, cut, channel, *, checkpoint=lambda: None, store=save):
    session, seal, reader, epoch, op = identity
    gate = Gate()
    gate.activate((session, seal, PIN), load(archive.read_bytes()))
    ticket = gate.grant(reader, gate.session)
    require(ticket[1] == epoch, "epoch")
    observer = OperationBook(ticket, gate)
    status, rows = gate.read(reader, ticket, checkpoint, op)
    require(status == "history" and gate.used[ticket, op] == status, "unfinished")
    payload = encode(["result/1", identity, PIN, rows])
    store(folder/"body", payload)
    if cut == "before":
        os._exit(71)
    commit = encode(["commit/1", identity, digest(payload), gate.versions[ticket, op]])
    store(folder/"commit", commit)
    if cut == "lost":
        os._exit(72)
    require(observer.accept((ticket, op), status) == "current", "unconfirmed")
    channel.send_bytes(encode(["receipt/1", identity, digest(commit), status]))
    channel.close()


def classify(identity, rows, body, commit, receipt):
    # Independently reconstruct the exact admissible bytes, including the expected operation.
    if (body != encode(["result/1", identity, PIN, rows]) or
            commit != encode(["commit/1", identity, digest(body), [[1,"pending"],[2,"history"]]])):
        return "unknown", "unknown"
    known = receipt == encode(["receipt/1", identity, digest(commit), "history"])
    return "committed", "history" if known else "unknown"


def inspect_only(folder, archive, identity, channel):
    rows = load(archive.read_bytes())
    require(digest((archive.parent/"sealed").read_bytes()) == identity[1], "seal")
    body, commit, ack = [(folder/n).read_bytes() if (folder/n).exists() else b""
                         for n in ("body", "commit", "ack")]
    decision = classify(identity, rows, body, commit, ack)
    for wrong in (identity[:-1]+(5,), ("0"*32,)+identity[1:]):
        require(classify(wrong, rows, body, commit, ack) == ("unknown","unknown"), "identity")
    require(classify(identity, rows, body, commit[:-1], ack) == ("unknown","unknown"), "truncated")
    require(classify(identity, rows, body[:-1], commit, ack) == ("unknown","unknown"), "body")
    channel.send_bytes(encode(decision))
    channel.close()


def child(target, args, expected):
    ctx = mp.get_context("spawn")
    incoming, outgoing = ctx.Pipe(duplex=False)
    proc = ctx.Process(target=target, args=(*args, outgoing))
    proc.start()
    outgoing.close()
    try:
        proc.join(12)
        require(proc.exitcode == expected, ("child exit", proc.exitcode))
        try:
            return incoming.recv_bytes(1024)
        except EOFError:
            return b""
    finally:
        incoming.close()
        if proc.is_alive():
            proc.terminate()
            proc.join(3)
        proc.close()


def snapshot(folder):
    return {p.name:p.read_bytes() for p in folder.iterdir()}


def review(work):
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
    cases = [("confirmed", 0, "committed", "history"),
             ("before", 71, "unknown", "unknown"),
             ("lost", 72, "committed", "unknown")]
    reports = []
    for op, (cut, code, audit, caller) in enumerate(cases, 2):
        folder = work/cut
        folder.mkdir()
        args = (folder, source/"room.rn1", (sid, seal, "A", 1, op))
        reply = child(writer, (*args, cut), code)
        if reply:
            save(folder/"ack", reply)
        files = snapshot(folder)
        require(set(files) == {"confirmed":{"body","commit","ack"}, "before":{"body"},
                               "lost":{"body","commit"}}[cut], "write boundary")
        result = json.loads(child(inspect_only, args, 0))
        require(result == [audit, caller], "restart mismatch")
        require(snapshot(folder) == files and snapshot(source) == original, "mutation")
        reports.append(dict(operation=op, cut=cut, exit=code, audit=result[0], caller=result[1],
                            bytes={k:len(v) for k,v in sorted(files.items())}))
    print(json.dumps(dict(platform=sys.platform, archive=PIN, sourceBytes=len(original["room.rn1"]),
                          unchanged=True, cases=reports, retry=False), separators=(",", ":")))


if __name__ == "__main__":
    require(__debug__ and Path.cwd() == ROOT, "run at checkout root without -O")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as directory:
        review(Path(directory))
