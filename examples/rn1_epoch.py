# SPDX-License-Identifier: MIT
"""RNE1 local software batches. Use a trusted checkout and a fresh source number."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import rn1_epoch as epoch

BASE = ROOT / "build" / "rn1-epoch"
MS = 1000000


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def location(source):
    require(type(source) is int and 1 <= source < 2**31, "source")
    target = BASE / str(source)
    require(target.resolve() == target, "redirected")
    return target


def load(path, limit):
    require(not path.is_symlink() and path.resolve() == path, "redirected")
    if not path.exists():
        return None
    require(path.is_file(), "not_regular")
    with path.open("rb") as f:
        data = f.read(limit + 1)
    require(len(data) <= limit, "too_large")
    return data


def read(selector, at_ms):
    match = re.fullmatch(r"([1-9][0-9]{0,9}):(11|12):([12]):([0-9a-f]{64})", selector)
    require(match and type(at_ms) is int and 0 <= at_ms <= (2**63-1)//MS, "selection")
    key = tuple(map(int, match.groups()[:3]))
    source, clock, step = key
    require(clock == 10 + step, "selection")
    folder = location(source)
    data = load(folder / f"{step}.rn1", epoch.MAX_ARCHIVE)
    if data is None:
        return epoch.Decision("unknown", "archive_missing")
    proof = load(folder / f"{step}.seal", epoch.MAX_SEAL)
    return epoch.review(key, match[4], data, proof, at_ms * MS)


async def exchange(binary, source):
    """A private pipe to the compiled, fixed example. Two bounded epochs."""
    child = await asyncio.create_subprocess_exec(
        str(binary), stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE, limit=256)
    reader = epoch.Reader()
    prior, sessions = None, []
    try:
        child.stdin.write(f"{source}\n".encode("ascii"))
        for step in (1, 2):
            key = (source, 10+step, step)
            require(reader.open(key, 4).state == "opened", "open")
            old = None
            if prior is not None:
                old = reader.feed(prior)
                require(old.state == "rejected" and old.reason == "wrong_origin" and
                        reader.current(key, 0).reason == "not_visible", "old_row")
            frames, events = [], []
            for index in range(4):
                frame = await child.stdout.readline()
                event = reader.feed(frame)
                require(event.state in {"measurement", "late"}, event.reason)
                frames.append(frame)
                events.append(event.state)
                if index == 0:
                    prior = frame
                    now = 9 * MS
                    require(reader.advance(key, now).state == "advanced" and
                            reader.current(key, now).state == "expired", "clock")
                    progress = ("%d %d %d %d\n" % (*key, now)).encode("ascii")
                    child.stdin.write(progress)
                    await child.stdin.drain()
            status, recording = reader.finish(key)
            require(status.state == "sealed", "incomplete")
            sessions.append((key, recording, frames, progress, events, old))
        child.stdin.close()
        require(not await child.stdout.read(1), "trailing")
        diagnostics = (await child.stderr.read(257)).replace(b"\r\n", b"\n")
        require(diagnostics == b"1 rejected visibility_order\n2 rejected visibility_order\n",
                "diagnostic")
        require(await child.wait() == 0, "producer")
        return sessions, diagnostics
    finally:
        if child.returncode is None:
            try:
                child.kill()
            except ProcessLookupError:
                pass
            await child.wait()


def record(source):
    folder = location(source)
    # Refuse a reused ID. Keep partial files on failure, never auto-resume.
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        exe = Path(temp) / ("batch.exe" if os.name == "nt" else "batch")
        subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic",
                        "-Werror", "-Iinclude", "-Isrc/experimental", "examples/rn1_epoch.cpp",
                        "-o", exe], cwd=ROOT, check=True, timeout=120)
        sessions, diagnostics = asyncio.run(asyncio.wait_for(exchange(exe, source), 15))
    reports = []
    for key, recording, frames, progress, events, old in sessions:
        step = key[2]
        for suffix, data in (("rn1", recording.archive), ("seal", recording.seal)):
            with (folder / f"{step}.{suffix}").open("xb") as f:
                require(f.write(data) == len(data), "short_write")
        ticket = "%d:%d:%d:%s" % (*key, recording.pin)
        then = read(ticket, 10)
        require(then.state == "history" and then.reason == "expired_then", "readback")
        reports.append(dict(selector=ticket, old_first=old.reason if old else None,
                            events=events, at_10ms=then.reason, frame_B=sum(map(len, frames)),
                            progress_B=len(progress), archive_B=len(recording.archive),
                            seal_B=len(recording.seal), selector_B=len(ticket)))
    return dict(state="recorded", sessions=reports, id_B=len(str(source))+1,
                diagnostics=diagnostics.decode().splitlines(), diagnostic_B=len(diagnostics))


def main():
    parser = argparse.ArgumentParser(description="Two simulation clocks / 两个仿真时钟")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("record", help="New local run / 新建本地示例").add_argument("source", type=int)
    query = commands.add_parser("read", help="History only / 只查历史")
    query.add_argument("selector")
    query.add_argument("at_ms", type=int)
    args = parser.parse_args()
    try:
        if args.command == "record":
            result = record(args.source)
        else:
            result = dict(read(args.selector, args.at_ms)._asdict(), at_ms=args.at_ms)
    except FileExistsError:
        result = dict(state="rejected", reason="already_exists")
    except ValueError as exc:
        result = dict(state="rejected", reason=str(exc))
    except (OSError, RuntimeError, asyncio.TimeoutError, subprocess.SubprocessError) as exc:
        result = dict(state="unknown", reason=type(exc).__name__)
    print(json.dumps(dict(result, current=False, processing="unknown", retry=False)))
    return {"recorded": 0, "history": 0, "unknown": 3}.get(result["state"], 2)


if __name__ == "__main__":
    sys.exit(main())
