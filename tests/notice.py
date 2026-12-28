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


def display(indices):
    # Only actual RVF1 frames. No corrections, predicted values or RVR1 header.
    raw = recording()[16:]
    return b"".join(raw[(i-1)*48:i*48] for i in indices)


REFRESH = (1, 3, 6, 8, 12, 16)
ORDINARY = tuple(i for i in range(1, 20) if i != 5)


def events(velocity, budget):
    # Literal transcript, not a second implementation of the admission algorithm.
    def frame(kind, ref, event, target=0, expiry=0, value=0., width=0., flag=0):
        return seal(BODY.pack(b"RDN1", 0, kind, flag, 0, 0, 1, ref, event * MS,
                              target * MS, expiry * MS, value, width))

    start = frame(1, budget, 0, 350, 2100, 0.25, 0.25 if velocity else 0, int(velocity))
    close = frame(6, 0, 1908)
    if budget in (144, 145):
        return start + frame(6, 0, 108)
    check(budget == LIMIT, "unexpected test budget")
    n1, n3 = frame(2, 1, 108, 100), frame(2, 3, 308, 300)
    n6, n8 = frame(2, 6, 608, 600), frame(2, 8, 808, 800)
    n12, n16 = frame(2, 12, 1208, 1200), frame(2, 16, 1608, 1600)
    if not velocity:
        return start + n1 + n3 + n6 + n8 + n12 + n16 + close
    return b"".join([
        start, n1,
        frame(3, 2, 208, 300, 345, 20.375, 0.25),
        frame(4, 2, 308, 300), n3, n6,
        frame(3, 7, 708, 800, 845, 21., 0.25),
        frame(4, 7, 808, 800, value=2.), n8, n12, n16, close,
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
    yield "over_budget", alter(0, 7, len(valid) - 1)
    yield "time_rollback", alter(2, 8, 107 * MS)
    yield "late_hint", alter(2, 8, 300 * MS)
    yield "width_exceeds_grant", alter(2, 12, 0.5)
    yield "nonfinite_estimate", alter(2, 11, float("nan"))
    yield "contradictory_capture", alter(4, 9, 301 * MS)
    yield "impossible_freshness", alter(0, 9, 8 * MS)
    # Give H2 an explicit N2. With a 95 ms limit, target - issue (92 ms)
    # fits but target - capture (100 ms) does not. N1 alone cannot prove that.
    known = list(BODY.unpack(frames[1][:-4]))
    known[7:10] = [2, 208 * MS, 200 * MS]
    short_age = alter(0, 9, 95 * MS)
    yield "known_stale_source", short_age[:SIZE] + seal(BODY.pack(*known)) + short_age[2*SIZE:]
    hold = events(False, LIMIT)
    older = list(BODY.unpack(hold[2*SIZE:3*SIZE-4]))
    older[9] = 99 * MS
    yield "regressing_capture", hold[:2*SIZE]+seal(BODY.pack(*older))+hold[3*SIZE:]
    yield "wrong_settlement", alter(3, 7, 3)
    yield "wrong_target", alter(3, 9, 301 * MS)
    yield "early_correction", alter(3, 8, 299 * MS)
    # End after C7 so its new event time cannot trigger a separate N8 rollback.
    yield "expired_correction", alter(7, 8, 845 * MS)[:8*SIZE] + frames[-1]
    yield "contradictory_step_capture", alter(8, 9, 801 * MS)
    yield "repeated_refresh", alter(10, 7, 12)
    yield "repeated_notice", alter(4, 7, 1)
    yield "notice_before_settlement", b"".join(frames[:3] + [frames[4], frames[3]] + frames[5:])
    yield "unsettled_close", b"".join(frames[:7] + frames[-1:])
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


def legacy_gap(exe):
    # The revised sender has no pending hint at #5. Keep accepting the
    # previous complete transcript and its explicit gap invalidation.
    data = events(True, LIMIT)
    def event(kind, source, at, target, expiry=0, value=0., width=0.):
        return seal(BODY.pack(b"RDN1", 0, kind, 0, 0, 0, 1, source, at * MS,
                              target * MS, expiry * MS, value, width))
    prefix = (data[:5*SIZE] + event(3, 3, 308, 400, 445, 20.5, 0.25)
              + event(4, 3, 408, 400) + event(3, 4, 408, 500, 545, 20.625, 0.25))
    suffix = data[5*SIZE:8*SIZE] + data[-SIZE:]
    old = prefix + event(5, 4, 508, 500) + suffix
    check(len(old) == LIMIT, "prior transcript")
    run(exe, "--inspect", data=old)
    run(exe, "--inspect", data=prefix + suffix, ok=False)
    run(exe, "--inspect", data=prefix + event(5, 4, 508, 500, value=1.) + suffix, ok=False)


def expired_lease(exe):
    valid = events(False, LIMIT)
    last = list(BODY.unpack(valid[-SIZE:-4]))
    last[3], last[8] = 1, 2100*MS
    run(exe, "--inspect", data=valid[:-SIZE]+seal(BODY.pack(*last)))
    last[8] -= 1
    run(exe, "--inspect", data=valid[:-SIZE]+seal(BODY.pack(*last)), ok=False)


def displayed(exe, options, indices):
    # The CLI labels the full archive and the display separately. At the gap
    # the screen holds #3 (or #4 in ordinary fallback), never raw #5.
    lines = run(exe, *options).splitlines()
    actual = [line.strip() for line in lines if line.strip().startswith(b"Display ")]
    expected = []
    last = None
    for i in range(1, 21):
        if i in indices:
            value = 20 + i / 8 if i <= 7 else 23
            last = f"Display #{i} = {value:g} C".encode("ascii")
        expected.append(last if last is not None and i != 20 else b"Display unavailable")
    check(actual == expected, "measured display timeline " + str(options))


def main(exe):
    displayed(exe, [], REFRESH)
    displayed(exe, ["--velocity"], REFRESH)
    displayed(exe, ["--budget", "144"], ())
    displayed(exe, ["--budget", "144", "--fallback"], ORDINARY)
    for index, reason in ((5, b"display gap | hold last fresh measurement"),
                          (8, b"miss | hints disabled"), (19, b"cancelled"),
                          (20, b"reader revoked")):
        one = run(exe, "--at", str(index), "--velocity")
        check(one.count(b"Measured #") == 1 and reason in one, "focus")
        if index == 5:
            check(b"invalidate hint" not in one, "unexpected pending hint")
        if index == 8:
            check(b"Measured #8 = 23 C" in one and b"residual 2" in one
                  and b"notice budget exhausted" not in one, "step refresh")
    unavailable = run(exe, "--budget", "144", "--at", "1")
    check(b"notice budget exhausted | unavailable" in unavailable, "silent budget fallback")
    for other in ("--events", "--record"):
        run(exe, "--display", other, ok=False)
        run(exe, other, "--display", ok=False)
    run(exe,"--at","0",ok=False)
    run(exe,"--at","21",ok=False)
    run(exe,"--at","8","--events",ok=False)
    expected = recording()
    counts = []
    values = []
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
            observed = run(exe, *opts, "--display")
            check(observed == (display(REFRESH) if budget == LIMIT else b""), "display observations")
            values.append(len(observed))
            if budget == 144:
                check(run(exe, *opts, "--fallback", "--events") == data, "fallback notifications")
                check(run(exe, *opts, "--fallback", "--display") == display(ORDINARY),
                      "fallback observations")
                check(run(exe, *opts, "--fallback", "--record") == expected, "fallback changed archive")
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
    legacy_gap(exe)
    expired_lease(exe)
    print(json.dumps(dict(pipe_pairs=len(counts), event_bytes=counts, display_bytes=values,
                          fallback_bytes=len(display(ORDINARY)), rejected=denied,
                          reader_closed=True, archive_on_disconnect=True, lease_checked=True, recorded=20, recording_bytes=len(expected),
                          recording_sha256=hashlib.sha256(expected).hexdigest())))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: notice.py path-to-rove-notify")
    main(Path(sys.argv[1]).resolve(strict=True))
