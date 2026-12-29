# SPDX-License-Identifier: MIT
"""Run with -I -B, a normal manager and the standalone journal test binary."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import manager as m

build = (m.ROOT / "build").resolve(strict=True)
normal, probe = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
m.check(normal != probe and all(p.is_relative_to(build) for p in (normal, probe)), "test binaries")
files = {"LICENSE": b"test", "NOTICE": b"simulation", "README.md": b"instructions",
         "tools/verify.py": b"# fixture", "site/index.html": b"test", m.APP: normal.read_bytes()}
old = m.release(files, m.OLD)
files[m.MANAGER] = normal.read_bytes()
files[m.NOTIFY] = normal.read_bytes()
files[m.WORKER] = files[m.DELIVERY] = normal.read_bytes()
if m.WIN:
    files["RoveSetup.exe"] = normal.read_bytes()
new = m.release(files, m.NEW)


def exercise(work, mode):
    t = m.Exercise(normal, work, old, new)
    t.call("install", t.old)
    t.call("update", t.new)
    state = t.root / ".rove" / "current"
    original = state.read_bytes()
    keep = t.root / "user.rvr"
    keep.write_bytes(b"retained")
    with subprocess.Popen([probe, "uninstall", "--root", t.root], cwd=work,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as child:
        timer = threading.Timer(45, child.kill)
        timer.start()
        try:
            m.check(child.stdout.readline().rstrip(b"\r\n") == b"before", "pre-commit barrier")
            t.call("status", good=False, error="busy_or_invalid_owner")
            m.check(state.read_bytes() == original, "old snapshot")
            scratch, = state.parent.glob("part-*")
            pending = scratch.read_bytes()
            body, digest, empty = pending.rsplit(b"\n", 2)
            m.check(not empty and m.sha(body+b"\n").encode() == digest and
                    body.splitlines()[4] == b"removing", "staged checksum")
            if mode == "missing":
                scratch.unlink()
                out, err = child.communicate(b"+", timeout=15)
                m.check(child.returncode != 0 and not err and
                        json.loads(out)["error"] == "unsafe_source", "missing stage")
            elif mode == "after":
                child.stdin.write(b"+")
                child.stdin.flush()
                m.check(child.stdout.readline().rstrip(b"\r\n") == b"after", "post-commit barrier")
                t.call("status", good=False, error="busy_or_invalid_owner")
                m.check(state.read_bytes() == pending, "committed snapshot")
                child.kill()
                m.check(child.wait(timeout=10) != 0, "interrupted")
            else:
                child.communicate(timeout=15)
                m.check(child.returncode == 71, "cancel")
        finally:
            timer.cancel()
            if child.poll() is None:
                child.kill()
    committed = mode == "after"
    m.check(state.read_bytes() == (pending if committed else original), "restart snapshot")
    m.check(t.state(m.NEW, m.OLD)["removing"] == committed, "restart phase")
    if committed:
        t.call("verify", good=False, error="removal_in_progress")
    else:
        t.call("verify")
    t.call("uninstall")
    m.check(not state.exists() and not t.image(m.NEW).exists() and
            not t.image(m.OLD).exists() and keep.read_bytes() == b"retained" and
            t.marker.read_bytes() == b"private-example", "recovery")
    if mode == "cancel":
        m.check(scratch.read_bytes() == pending, "unidentified stage preserved")


def unavailable(work):
    t = m.Exercise(normal, work, old, new)
    t.call("install", t.old)
    t.call("update", t.new)
    state = t.root / ".rove" / "current"
    saved = state.read_bytes()
    for injected in ([None] if m.WIN else [None, "ROVE_TEST_NODATA", "ROVE_TEST_READ_NODATA"]):
        if not injected:
            state.unlink()
        baseline = m.snapshot(t.root)
        for op in ("status", "verify", "install", "update", "rollback", "uninstall"):
            args = [op, "--root", t.root]
            if op in ("install", "update"):
                args.extend(["--source", t.new])
            if injected:
                proc = subprocess.run([probe, *args], cwd=work, timeout=10,
                                      stdin=subprocess.DEVNULL, capture_output=True,
                                      env={**os.environ, injected: "1"})
                out = json.loads(proc.stdout)
                m.check(proc.returncode == 1 and not proc.stderr and not out["ok"] and
                        out["error"] == "storage_no_data", "injected ENODATA " + op)
            else:
                t.command(*args, good=False, error="journal_missing")
            m.check(m.snapshot(t.root) == baseline, "no mutation " + op)
        if not injected:
            state.write_bytes(saved)  # fixture restore only
        t.state(m.NEW, m.OLD)
        t.call("verify")
        print(injected or "absent current", "recovered")
    t.call("rollback")
    t.state(m.OLD, m.NEW)
    t.call("uninstall")
    m.check(t.marker.read_bytes() == b"private-example", "retained")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=build, prefix="journal-loss-") as folder:
        unavailable(Path(folder))
    for case in ("cancel", "missing", "after"):
        with tempfile.TemporaryDirectory(dir=build, prefix="journal-") as folder:
            exercise(Path(folder), case)
            print(case, "passed", flush=True)
    print("journal checks", m.checks)
