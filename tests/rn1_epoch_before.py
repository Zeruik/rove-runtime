# SPDX-License-Identifier: MIT
"""Reproduce the unscoped baseline with a native sender and existing Python APIs."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import rn1_epoch_cases as ref
from tools import observation_entry, rove_node as rn

FLAGS = ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
         "-Iinclude", "-Isrc/experimental"]


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def run(cmd, folder, data=b"", timeout=15):
    result = subprocess.run(cmd, cwd=folder, input=data, capture_output=True, timeout=timeout)
    if result.returncode != 0 or result.stderr:
        raise RuntimeError((result.returncode, result.stderr[:200]))
    return result.stdout.replace(b"\r\n", b"\n")


def build(folder, name):
    target = folder / ("producer.exe" if os.name == "nt" else "producer")
    run(["g++", *FLAGS, name, "-o", target], ROOT, timeout=120)
    return target


def setup():
    (ROOT / "build").mkdir(exist_ok=True)
    return tempfile.TemporaryDirectory(prefix="rn1-epoch-", dir=ROOT / "build")


def environment():
    return dict(os=platform.system(), arch=platform.machine(), python=platform.python_version(),
                gxx=run(["g++", "-dumpfullversion"], ROOT).decode().strip(), flags=FLAGS,
                cases_sha256=sha256(Path(ref.__file__).read_bytes()).hexdigest())


def replay(actual):
    n = rn.Node({3: rn.Intent()})
    buf = io.BytesIO()
    recording = rn.Recorder(buf)
    seen = []
    for line in actual:
        seen.extend(event["event"] for event in n.feed(line))
        recording.append(line)
    recording.finish()
    need(tuple(seen) == ref.EVENTS and buf.getvalue() == ref.ARCHIVE, "original bytes")
    return buf.getvalue()


def reject(n, row):
    try:
        n.feed(row)
    except ValueError as error:
        return str(error)
    raise ValueError("expected original refusal")


def baseline(folder):
    out = run([build(folder, "tests/rn1_epoch_before.cpp")], folder).splitlines(True)
    need(out[:2] == [ref.ROWS[0], ref.SLOW] and len(out) == 10, "old sender")
    stalled = rn.Node({3: rn.Intent()})
    stalled.feed(out[0])
    stalled.advance(9*ref.MS)
    denial = reject(stalled, out[1])
    need(stalled.closed and "clock regression" in denial, "advance closed")

    a, b = out[2:6], out[6:]
    first, second = replay(a), replay(b)
    n = rn.Node({3: rn.Intent()})
    # Out-of-band fixture order is known to this test only. Give the old row
    # to a fresh reader before the indistinguishable new row.
    mistaken = n.feed(a[0])
    duplicate = reject(n, b[0])
    need(mistaken[0]["event"] == "measurement" and "duplicate" in duplicate, "collision")
    path = folder / "second.rn1"
    path.write_bytes(second)
    pin_a = first.splitlines()[-1][4:].decode()
    same = observation_entry.history(path, expected_sha256=pin_a)
    need(len(same) == 4 and all(r["event"] == "history" for r in same), "pin semantics")
    need(first == second == path.read_bytes(), "archive changed")
    for key in (ref.A, ref.B):
        for at, *wanted in ref.AS_OF:
            need(list(ref.history_reference(key, ref.pin(key), first, ref.seal(key), at)) == wanted,
                 "manual time expectation")
    return dict(**environment(), source_rows=[line.decode().strip() for line in out],
                advance_ns=9*ref.MS, refusal=denial, closed=stalled.closed,
                fresh_reader_old_row=mistaken, actual_new_row=duplicate, equal_content=first == second,
                bytes_each=len(first), body_digest=pin_a, archive_sha256=sha256(first).hexdigest(),
                second_read_with_first_body_digest=[r["event"] for r in same],
                manual_B={name: ref.reference(ref.B, packet, pos, now)
                          for name, packet, pos, now in ref.probes()})


if __name__ == "__main__":
    with setup() as tmp:
        print(json.dumps(baseline(Path(tmp)), indent=2))
