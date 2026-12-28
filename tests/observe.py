# SPDX-License-Identifier: MIT
"""POSIX-only reader across a bounded, paused uninstall. Run with -I -B."""
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import journal as j

m = j.m
m.check(not m.WIN, "POSIX reader only")


def observe(work):
    t = m.Exercise(j.normal, work, j.old, j.new)
    t.call("install", t.old)
    t.call("update", t.new)
    state = t.root / ".rove" / "current"
    before = state.read_bytes()
    counts = dict(old=0, new=0, missing=0, other=0, reversed=0)
    started, seen, done = threading.Event(), threading.Event(), threading.Event()

    def reader():
        while not done.is_set():
            try:
                stage = "open"
                fd = os.open(state, os.O_RDONLY)
                try:
                    stage = "stat"
                    os.fstat(fd)
                    stage = "read"
                    data = os.read(fd, 16385)
                finally:
                    os.close(fd)
            except FileNotFoundError:
                counts["missing"] += 1
                continue
            except OSError as error:
                key = stage + "_errno_" + str(error.errno)
                counts[key] = counts.get(key, 0) + 1
                counts["other"] += 1
                if counts["other"] >= 50:
                    break
                continue
            if data == before:
                counts["old"] += 1
                if seen.is_set():
                    counts["reversed"] += 1
                started.set()
            elif data == after:
                counts["new"] += 1
                seen.set()
            else:
                counts["other"] += 1

    with subprocess.Popen([j.probe, "uninstall", "--root", t.root], cwd=work,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        timer = threading.Timer(20, p.kill)
        timer.start()
        thread = threading.Thread(target=reader)
        try:
            m.check(p.stdout.readline().strip() == b"before", "pre")
            scratch, = state.parent.glob("part-*")
            after = scratch.read_bytes()
            thread.start()
            m.check(started.wait(3), "old state")
            p.stdin.write(b"+")
            p.stdin.flush()
            m.check(p.stdout.readline().strip() == b"after", "post")
            seen.wait(5)
        finally:
            done.set()
            if thread.ident is not None:
                thread.join(5)
            timer.cancel()
            if p.poll() is None:
                p.kill()
    print(counts, flush=True)
    m.check(not thread.is_alive(), "observer stalled")
    t.call("uninstall")
    m.check(t.marker.read_bytes() == b"private-example", "retention")
    return seen.is_set() and not any(counts[k] for k in ("missing", "other", "reversed"))


results = []
for _ in range(3):
    with tempfile.TemporaryDirectory(dir=j.build, prefix="journal-observe-") as folder:
        results.append(observe(Path(folder)))
m.check(all(results), "snapshot anomaly")
