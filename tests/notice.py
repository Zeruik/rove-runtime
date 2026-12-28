# SPDX-License-Identifier: MIT
"""Independent RFC 004 byte oracle and anonymous-pipe exercise. No SDK imports."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess as sp
import sys
import zlib
import tempfile

MS = 1_000_000
SIZE = 72
LIMIT = 936
TIMEOUT = 10
BODY = struct.Struct("<4sBBBBIQQQQQdd")


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def seal(body):
    return body + struct.pack("<I", zlib.crc32(body))


def recording():
    data = seal(struct.pack("<4sII", b"RVR1", 48, 20))
    for i in range(1, 21):
        value = 20 + i / 8 if i <= 7 else 23.0
        data += seal(struct.pack("<4sBBBBIQQdd", b"ROVE", 1, 0, 1, 0, 48, i,
                                 100 * i * MS, value, 0.04))
    return data


def events(velocity, budget):
    # Literal transcript, not a second implementation of the admission algorithm.
    def frame(kind, ref, event, target=0, expiry=0, value=0., width=0., flag=0):
        return seal(BODY.pack(b"RDN1", 0, kind, flag, 0, 0, 1, ref, event * MS,
                              target * MS, expiry * MS, value, width))

    start = frame(1, budget, 0, 350, 2100, 0.25, 0.25 if velocity else 0, int(velocity))
    close = frame(6, 0, 1908)
    if budget in (144, 145):
        return start + close
    check(budget == LIMIT, "unexpected test budget")
    n1, n3 = frame(2, 1, 108, 100), frame(2, 3, 308, 300)
    n6, n8 = frame(2, 6, 608, 600), frame(2, 8, 808, 800)
    if not velocity:
        return start + n1 + n3 + n6 + n8 + close
    return b"".join([
        start, n1,
        frame(3, 2, 208, 300, 345, 20.375, 0.25),
        frame(4, 2, 308, 300), n3,
        frame(3, 3, 308, 400, 445, 20.5, 0.25),
        frame(4, 3, 408, 400),
        frame(3, 4, 408, 500, 545, 20.625, 0.25),
        frame(5, 4, 508, 500), n6,
        frame(3, 7, 708, 800, 845, 21., 0.25),
        frame(4, 7, 808, 800, value=2.), close,
    ])


def corruptions():
    valid = events(True, LIMIT)
    frames = [valid[i:i+SIZE] for i in range(0, len(valid), SIZE)]

    def alter(index, field, value):
        parts = BODY.unpack(frames[index][:-4])
        edited = seal(BODY.pack(*parts[:field], value, *parts[field+1:]))
        return b"".join(frames[:index] + [edited] + frames[index+1:])

    yield "empty", b""
    yield "torn", valid[:-1]
    yield "eof_before_close", valid[:-SIZE]
    yield "trailing", valid + b"\0"
    yield "two_streams", valid + valid
    yield "bad_crc", valid[:-1] + bytes([valid[-1] ^ 1])
    yield "unknown_magic", alter(0, 0, b"RDN2")
    yield "unknown_minor", alter(0, 1, 1)
    yield "unknown_kind", alter(1, 2, 7)
    yield "reserved", alter(1, 4, 1)
    yield "negative_zero_unused", alter(1, 11, -0.)
    yield "cross_field", alter(2, 5, 1)
    yield "cross_generation", alter(2, 6, 2)
    yield "zero_generation", alter(0, 6, 0)
    yield "over_budget", alter(0, 7, LIMIT - 1)
    yield "time_rollback", alter(2, 8, 107 * MS)
    yield "late_hint", alter(2, 8, 300 * MS)
    yield "width_exceeds_grant", alter(2, 12, 0.5)
    yield "nonfinite_estimate", alter(2, 11, float("nan"))
    yield "contradictory_capture", alter(4, 9, 301 * MS)
    yield "impossible_freshness", alter(0, 9, 8 * MS)
    yield "known_stale_source", alter(0, 9, 95 * MS)
    hold = events(False, LIMIT)
    older = list(BODY.unpack(hold[2*SIZE:3*SIZE-4]))
    older[9] = 99 * MS
    yield "regressing_capture", hold[:2*SIZE]+seal(BODY.pack(*older))+hold[3*SIZE:]
    yield "wrong_settlement", alter(3, 7, 3)
    yield "wrong_target", alter(3, 9, 301 * MS)
    yield "early_correction", alter(3, 8, 299 * MS)
    yield "expired_correction", alter(11, 8, 845 * MS)
    yield "repeated_notice", alter(4, 7, 1)
    yield "notice_before_settlement", b"".join(frames[:3] + [frames[4], frames[3]] + frames[5:])
    yield "unsettled_close", b"".join(frames[:-2] + frames[-1:])
    yield "hold_with_hint", events(False, LIMIT)[:SIZE] + valid[SIZE:]
    yield "recording_as_event", recording()


def run(exe, *args, data=b"", ok=True):
    result = sp.run([exe, *args], input=data, capture_output=True, timeout=TIMEOUT)
    check(result.returncode == (0 if ok else 2), "exit " + str(args))
    if not ok:
        check(not result.stdout, "partial output on rejection")
    return result.stdout


def pipe(exe, options):
    # The consumer, not Python, receives the writer's stdout directly.
    source = sp.Popen([exe, *options, "--events"], stdin=sp.DEVNULL,
                      stdout=sp.PIPE, stderr=sp.DEVNULL)
    sink = None
    try:
        sink = sp.Popen([exe, "--inspect"], stdin=source.stdout, stdout=sp.DEVNULL,
                        stderr=sp.DEVNULL)
        source.stdout.close()
        check(sink.wait(timeout=TIMEOUT) == 0, "consumer exit")
        check(source.wait(timeout=TIMEOUT) == 0, "producer exit")
    finally:
        source.stdout.close()
        for child in (sink, source):
            if child is not None and child.poll() is None:
                child.kill()
                child.wait(timeout=TIMEOUT)


def disconnected(exe):
    # Close before spawn. These tiny streams would otherwise fit in a pipe buffer.
    reader, writer = os.pipe()
    os.close(reader)
    with os.fdopen(writer, "wb") as output:
        result = sp.run([exe, "--velocity", "--events"], stdin=sp.DEVNULL,
                        stdout=output, stderr=sp.DEVNULL, timeout=TIMEOUT)
    check(result.returncode != 0, "reader departure not detected")


def saved_before_disconnect(exe):
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp)/"room.rvr"
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as output:
            result = sp.run([exe, "--save", "--velocity", "--events"], cwd=tmp, stdout=output,
                            stderr=sp.PIPE, timeout=TIMEOUT)
        check(result.returncode != 0 and file.read_bytes() == recording(), "archive on broken pipe")
        file.write_bytes(b"keep")
        result = sp.run([exe, "--save"], cwd=tmp, capture_output=True, timeout=TIMEOUT)
        check(result.returncode != 0 and file.read_bytes() == b"keep", "exclusive save")


def expired_lease(exe):
    valid = events(False, LIMIT)
    last = list(BODY.unpack(valid[-SIZE:-4]))
    last[3], last[8] = 1, 2100*MS
    run(exe, "--inspect", data=valid[:-SIZE]+seal(BODY.pack(*last)))
    last[8] -= 1
    run(exe, "--inspect", data=valid[:-SIZE]+seal(BODY.pack(*last)), ok=False)


def main(exe):
    for index,reason in ((5,b"invalidate hint from #4"),(8,b"residual 2"),
                         (19,b"cancelled"),(20,b"reader revoked")):
        one=run(exe,"--at",str(index),"--velocity")
        check(one.count(b"Measured #")==1 and reason in one,"focus")
    run(exe,"--at","0",ok=False)
    run(exe,"--at","21",ok=False)
    run(exe,"--at","8","--events",ok=False)
    expected = recording()
    counts = []
    for velocity in (False, True):
        for budget in (LIMIT, 144, 145):
            opts = ["--velocity"] if velocity else []
            if budget != LIMIT:
                opts += ["--budget", str(budget)]
            data = events(velocity, budget)
            actual = run(exe, *opts, "--events")
            check(actual == data, f"RDN1 mismatch {opts} length={len(actual)}")
            check(len(actual) <= budget, "budget")
            check(run(exe, *opts, "--record") == expected, "RVR1 changed")
            run(exe, "--inspect", data=data)
            pipe(exe, opts)
            counts.append(len(actual))
    check(not run(exe, "--budget", "143", "--events", ok=False), "partial underfunded stream")
    denied = []
    for name, bad in corruptions():
        try:
            run(exe, "--inspect", data=bad, ok=False)
        except RuntimeError as exc:
            raise RuntimeError("invalid stream handling: " + name) from exc
        denied.append(name)
    disconnected(exe)
    saved_before_disconnect(exe)
    expired_lease(exe)
    print(json.dumps(dict(pipe_pairs=len(counts), event_bytes=counts, rejected=denied,
                          reader_closed=True, archive_on_disconnect=True, lease_checked=True, recorded=20, recording_bytes=len(expected),
                          recording_sha256=hashlib.sha256(expected).hexdigest())))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: notice.py path-to-rove-notify")
    main(Path(sys.argv[1]).resolve(strict=True))
