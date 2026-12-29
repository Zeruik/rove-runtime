# SPDX-License-Identifier: MIT
"""Two ordered late history commits with an independently supervised worker."""
import json
import multiprocessing as mp
import os
from pathlib import Path
import shutil
import sys
import tempfile
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
from room_supervisor_review import (ROOT, PIN, fixture, prepare, inspect, writer, snapshot,
                                    encode, require, tree)


def owner(folder, op, dispatch, pending):
    dispatch.send_bytes(encode(prepare(folder, op)))
    dispatch.close()
    require(pending.wait(20), "worker never entered Gate")
    os._exit(81)


def worker(folder, dispatch, pending, release):
    sid, stamp, name, epoch, op = json.loads(dispatch.recv_bytes(512))
    dispatch.close()

    def pause():
        pending.set()
        require(release.wait(30), "commit not released")

    writer(folder/"results", folder/"source"/"room.rn1",
           (sid, tuple(stamp), name, epoch, op), "lost", None, checkpoint=pause)


def replacement(folder, early, report, committed):
    generation = uuid4().hex
    if early:
        inspect(folder, generation, report)
    require(committed.wait(20), "no worker exit")
    inspect(folder, generation, report)
    report.close()


def join(proc, code):
    proc.join(25)
    require(proc.exitcode == code, (proc.name, proc.exitcode))


def schedule(folder, op, early):
    ctx = mp.get_context("spawn")
    pending, release, committed = [ctx.Event() for _ in range(3)]
    rx, tx = ctx.Pipe(False)
    result, report = ctx.Pipe(False)
    old = ctx.Process(target=owner, args=(folder, op, tx, pending))
    reader = ctx.Process(target=worker, args=(folder, rx, pending, release))
    new = ctx.Process(target=replacement, args=(folder, early, report, committed))
    observations = []

    def observe(expected):
        require(result.poll(20), "audit timeout")
        value = json.loads(result.recv_bytes(512))
        require(value == [op, expected, "unknown"], "unexpected caller or audit")
        observations.append(value)

    try:
        reader.start()
        old.start()
        tx.close()
        rx.close()
        join(old, 81)
        require(reader.is_alive() and pending.is_set(), "reader did not survive")
        prior = tree(folder)
        require(not snapshot(folder/"results"), "premature result")
        if early:
            new.start()
            observe("unknown")
            require(tree(folder) == prior, "early inspection modified state")
        release.set()
        join(reader, 72)
        after = tree(folder)
        require(all(after.get(p) == data for p, data in prior.items()), "changed request")
        require(set(snapshot(folder/"results")) == {"body", "commit"}, "unexpected output")
        committed.set()
        if not early:
            new.start()
        observe("committed")
        join(new, 0)
        require(tree(folder) == after, "inspection modified evidence")
        return dict(order="inspect-first" if early else "commit-first", oldExit=81,
                    readerExit=72, observations=observations, extraBytes=sum(
                        len(b) for p,b in after.items() if p.parts[0] != "source"))
    finally:
        for conn in (rx, tx, result, report):
            conn.close()
        for proc in (reader, old, new):
            if proc.is_alive():
                proc.terminate()
                proc.join(3)
            proc.close()


def review(work):
    source, original = fixture(work)
    cases = []
    for op, early in enumerate((True, False), 2):
        folder = work/str(op)
        shutil.copytree(source, folder/"source")
        (folder/"results").mkdir()
        cases.append(schedule(folder, op, early))
        require(snapshot(folder/"source") == original == snapshot(source), "archive mutation")
    print(json.dumps(dict(platform=sys.platform, archive=PIN, cases=cases,
                          unchanged=True, retry=False), separators=(",", ":")))


if __name__ == "__main__":
    require(__debug__ and Path.cwd() == ROOT, "checkout root without -O")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as directory:
        review(Path(directory))
