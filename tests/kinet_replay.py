# SPDX-License-Identifier: MIT
"""Fixed synthetic profile. Pass Kinet replay stdout on stdin for an actual round trip."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

SOURCE = "0fc43950120e8336bc9b68f65e3e01b8d9b991ae2bfd877d2dfbbb28c6d2d3aa"
REPLAY = "d96f21135cdcf628926ab97bbddf916f8cb2f3fc03645d0f8ab1f739ffd82233"
meta = dict(device="lesson.imu", clock="local", origin_ns=0, drift_ppm=0,
            frame="world_xy", units=dict(ax="m/s^2", ay="m/s^2"))


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def fixture():
    for i in range(9):
        t = i * 12500000
        yield dict(meta, seq="A", stream="imu", n=i, source_ns=t, t_ns=t,
                   received_ns=t+1000000, flags=[],
                   values=dict(ax=1 if i == 7 else (i+1)/8, ay=-(i+1)/16))


def check(ok, what):
    if not ok:
        raise RuntimeError(what)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("--stdin", action="store_true", help="read the real Kinet CLI replay")
    parser.add_argument("--proof", type=Path, nargs=2, metavar=("INSPECT", "FRAMES"))
    a = parser.parse_args()
    if a.proof and not a.stdin:
        parser.error("--proof requires --stdin")
    exe = a.exe.resolve(strict=True)
    rows = list(fixture())
    data = b"".join(map(encode, rows))
    check(hashlib.sha256(data).hexdigest() == REPLAY, "fixture digest")
    if a.stdin:
        incoming = sys.stdin.buffer.read(5000)
        check(incoming.replace(b"\r\n", b"\n") == data, "unexpected Kinet input")
        data = incoming

    def run(blob):
        return subprocess.run([exe, "--replay"], input=blob, capture_output=True, timeout=8)

    result = run(data)
    check(result.returncode == 0 and not result.stderr, result.stderr)
    check(hashlib.sha256(result.stdout).hexdigest() == REPLAY, "subscriber replay digest")
    events = []
    for line in result.stdout.splitlines():
        row = json.loads(line)
        events.append({k: row[k] for k in ("seq","stream","n","source_ns","received_ns","flags","values")})
    recording = dict(schema="kinet.recording/1", source="synthetic", streams={"imu": meta}, events=events)
    check(hashlib.sha256(encode(recording)).hexdigest() == SOURCE, "canonical recording digest")
    visible = [max((r["n"] for r in events if r["received_ns"] <= t), default=None)
               for t in (0, 50000000, 100000000)]
    check(visible == [None, 3, 7], "visibility")

    if a.proof:
        inspect, frames = a.proof
        for p in a.proof:
            check(not p.is_symlink() and p.is_file() and p.stat().st_size <= 16384, "proof file")
        info = json.loads(inspect.read_bytes())
        check(info["source_id"] == SOURCE and info["version"] == "0.2.2" and
              info["source"] == "synthetic" and info["events"] == 9 and
              info["frames"] == 3 and info["hz"] == 20 and info["streams"] == {"imu": meta},
              "Kinet inspect")
        ticks = [json.loads(x) for x in frames.read_bytes().splitlines()]
        check(len(ticks) == 3, "aligned frame count")
        for i, tick in enumerate(ticks):
            n = visible[i]
            t = 50000000*i
            age = None if n is None else t-events[n]["source_ns"]
            check(tick["seq"] == "A" and tick["t_ns"] == t and tick["latest_n"]["imu"] == n
                  and tick["ages_ns"]["imu"] == age and "gap:imu" not in tick["flags"]
                  and ("missing:imu" in tick["flags"]) == (n is None), "aligned time")
            for axis in ("ax", "ay"):
                expected = None if n is None else events[n]["values"][axis]
                check(tick["values"][axis] == expected, "aligned value")

    def reject(blob, reason):
        rejected = run(blob)
        check(rejected.returncode == 2 and not rejected.stdout and
              rejected.stderr.strip() == reason.encode(), reason)

    for key, value, reason in (
            ("n", 7, "sequence"), ("n", 10, "sequence"),
            ("drift_ppm", 1, "profile_or_clock"), ("origin_ns", 1, "clock_fields"),
            ("source_ns", 99999999, "clock_skew"), ("t_ns", 100000001, "clock_skew"),
            ("received_ns", 99999999, "clock_skew"), ("received_ns", 101000001, "clock_skew"),
            ("flags", ["prediction"], "profile_or_clock"), ("frame", "other", "profile_or_clock"),
            ("values", dict(ax=0, ay=0), "values_or_encoding")):
        modified = rows[:-1] + [{**rows[-1], key: value}]
        reject(b"".join(map(encode, modified)), reason)
    reject(b"".join(map(encode, rows[:-1]+[rows[-2]])), "sequence")
    reject(data+b"\x1aextra", "trailing_input")
    reject(data[:-1], "row_size_or_count")
    reject(b"x"*513+b"\n", "row_size_or_count")
    print(json.dumps(dict(input="external replay" if a.stdin else "offline fixture",
                          proof_checked=bool(a.proof), delivered=len(events), visible=visible, rejected=15,
                          source_sha256=SOURCE, replay_sha256=REPLAY)))


if __name__ == "__main__":
    main()
