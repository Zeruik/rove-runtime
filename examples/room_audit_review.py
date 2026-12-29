# SPDX-License-Identifier: MIT
"""One bounded publication with an overlapping offline history review."""
import json
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import sys
import tempfile
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from room_supervisor_review import (ROOT, PIN, PY, run, fixture, prepare, writer, unpack,
                                    snapshot, require, tree, audit_view, load, digest)
from room_late_review import schedule, join
from room_receipt_review import challenge, SUITE


def publish(folder, key, pipe):
    def pause(stage):
        pipe.send_bytes(stage)
        require(pipe.poll(20) and pipe.recv_bytes(8) == b"go", "publication barrier")

    def store(path, data):
        marker = path.name == "commit"
        target = path.with_name("staged") if marker else path
        with target.open("xb") as f:
            split = len(data)//2
            require(f.write(data[:split]) == split, "short prefix")
            f.flush()
            os.fsync(f.fileno())
            pause(b"marker" if marker else b"body")
            require(f.write(data[split:]) == len(data)-split, "short suffix")
            f.flush()
            os.fsync(f.fileno())
        if marker:
            pause(b"ready")
            # Single immutable inode, create final name without replacing any earlier commit.
            os.link(target, path)
            pipe.send_bytes(b"linked")

    writer(folder/"results", folder/"source"/"room.rn1", key, "lost", None, store=store)


def overlap(folder):
    key = prepare(folder, 4)
    owner = uuid4().hex
    ctx = mp.get_context("spawn")
    control, peer = ctx.Pipe()
    proc = ctx.Process(target=publish, args=(folder, key, peer))

    def expect(stage):
        require(control.poll(20) and control.recv_bytes(16) == stage, "stage")

    def advance():
        control.send_bytes(b"go")

    def change():
        advance()
        expect(b"linked")

    proc.start()
    peer.close()
    try:
        views = []
        for stage in (b"body", b"marker"):
            expect(stage)
            require(audit_view(folder, owner) == (4, "unknown", "unknown"), "premature")
            views.append([stage.decode(), "unknown", "unknown"])
            advance()
        expect(b"ready")
        require(audit_view(folder, owner, change) == (None, "reselect", "unknown"), "mixed view")
        views.append(["publication", "reselect", "unknown"])
        join(proc, 72)
        saved = tree(folder)
        require(audit_view(folder, owner) == (4, "committed", "unknown"), "new selection")
        views.append(["new selection", "committed", "unknown"])
        require(tree(folder) == saved, "audit wrote evidence")
        # Truncation is injected only into a separate disposable copy.
        bad = folder.parent/"truncated"
        shutil.copytree(folder, bad)
        marker = bad/"results"/"commit"
        marker.write_bytes(marker.read_bytes()[:-1])
        require(audit_view(bad, owner) == (4, "unknown", "unknown"), "short commit")
        require(tree(folder) == saved, "source changed")
        views.append(["truncated copy", "unknown", "unknown"])
        return views
    finally:
        control.close()
        if proc.is_alive():
            proc.terminate()
            proc.join(3)
        proc.close()


def review(work):
    source, original = fixture(work)
    kit = work/"second"
    unpack(ROOT/"build/room-kit-1.0.0-preview.2/rove-room-sdk-1.0.0-preview.2.zip", SUITE, kit)
    dest = kit/"build/profile-history"/source.name
    shutil.copytree(source, dest)
    pin = digest(original["sealed"])
    meta = json.loads(run(*PY, "examples/room_flow.py", "inspect", source.name, "--pin", pin, cwd=kit))
    require(meta["samples"] == 12 and meta["current"] is False and meta["pin"] == pin, "old kit")
    rejected = challenge((source.name, pin, PIN), load(original["room.rn1"]))
    orders = []
    for op in (2, 3, 4):
        folder = work/str(op)
        shutil.copytree(source, folder/"source")
        (folder/"results").mkdir()
        if op == 4:
            views = overlap(folder)
        else:
            orders.append(schedule(folder, op, op == 2))
        require(snapshot(folder/"source") == original == snapshot(source) == snapshot(dest), "archive")
    print(json.dumps(dict(platform=sys.platform, archive=PIN, oldRows=meta["samples"], rejected=rejected,
                          orders=orders, views=views, unchanged=True, retry=False), separators=(",", ":")))


if __name__ == "__main__":
    require(__debug__ and Path.cwd() == ROOT, "checkout root without -O")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as directory:
        review(Path(directory))
