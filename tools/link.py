#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""A parent-managed pipe boundary for trusted local executables.

No listener or process discovery. The caller chooses the exact native worker.
Acknowledgements bind to the entire sample. A worker crash can still cause
redelivery of an unconfirmed sample, so use only side-effect-free consumers.
"""
from __future__ import annotations

import argparse
import binascii
import errno
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import threading
import time

BODY = struct.Struct("<4sBBBBIQQdd")
U32 = struct.Struct("<I")
WIDTH = BODY.size + U32.size
MAX_SEQ = (1 << 64) - 2
MAX_TIME = (1 << 63) - 1


def frame(kind: int, sequence: int, stamp: int = 0,
          celsius: float = 0.0, variance: float = 0.0) -> bytes:
    if kind not in (1, 2, 3, 4) or not 1 <= sequence <= MAX_SEQ:
        raise ValueError("invalid kind or sequence")
    if not (0 <= stamp <= MAX_TIME and -273.15 <= celsius <= 10000 and 0 <= variance <= 1e12):
        raise ValueError("invalid reading")
    if kind in (3, 4) and struct.pack("<Qdd", stamp, celsius, variance) != bytes(24):
        raise ValueError("nonzero health payload")
    body = BODY.pack(b"ROVE", 1, 0, kind, 0, WIDTH, sequence, stamp, celsius, variance)
    return body + U32.pack(binascii.crc32(body))


def expect(reply: bytes, request: bytes) -> None:
    if len(request) != WIDTH or request[6] not in (1, 3):
        raise ValueError("bad request")
    changed = request[:6] + bytes([request[6] + 1]) + request[7:-4]
    if reply != changed + U32.pack(binascii.crc32(changed)):
        raise ValueError("wrong acknowledgement")


class Channel:
    """Exactly one request in flight. A separate watchdog bounds blocking pipe I/O."""

    def __init__(self, exe: Path, mode: str = "graph", last: int = 0, stamp: int = 0,
                 timeout: float = 5.0, warmup: int = 0):
        if (type(timeout) not in (float, int) or not 0.05 <= timeout <= 60 or not math.isfinite(timeout)
                or type(last) is not int or type(stamp) is not int or not 0 <= last <= MAX_SEQ
                or not 0 <= stamp <= MAX_TIME or (not last and stamp) or mode not in ("graph", "codec")
                or type(warmup) is not int or not 0 <= warmup <= 1_000_000):
            raise ValueError("channel arguments")
        self.deadline = math.inf
        self.timeout = timeout
        self.expired = False
        self.done = threading.Event()
        self.process = subprocess.Popen(
            [str(exe.resolve(strict=True)), "worker", "--mode", mode,
             "--resume", str(last), "--stamp", str(stamp), "--warmup", str(warmup)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            bufsize=0, close_fds=True)
        self.guard = threading.Thread(target=self._watch, daemon=True)
        self.guard.start()

    def _watch(self):
        while not self.done.wait(min(self.timeout / 4, 0.1)):
            if time.monotonic() > self.deadline:
                self.expired = True
                if self.process.poll() is None:
                    self.process.kill()
                return

    def send(self, request: bytes) -> bytes:
        if len(request) != WIDTH:
            raise ValueError("frame width")
        self.deadline = time.monotonic() + self.timeout
        p = self.process
        sent = 0
        while sent < WIDTH:
            try:
                n = p.stdin.write(request[sent:])
            except OSError as exc:
                # Windows CRT can report EINVAL on a pipe whose reader has exited.
                if os.name == "nt" and exc.errno == errno.EINVAL and p.poll() is not None:
                    raise BrokenPipeError("worker ended") from exc
                raise
            if not n:
                raise BrokenPipeError("worker input closed")
            sent += n
        reply = bytearray()
        while len(reply) < WIDTH:
            data = p.stdout.read(WIDTH - len(reply))
            if not data:
                if self.expired:
                    raise TimeoutError("worker timeout")
                raise BrokenPipeError("worker output closed")
            reply.extend(data)
        self.deadline = math.inf
        return bytes(reply)

    def close(self, *, abort: bool = False) -> dict:
        p = self.process
        try:
            if abort and p.poll() is None:
                p.kill()
            if not p.stdin.closed:
                p.stdin.close()
            try:
                p.wait(timeout=self.timeout)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
                raise TimeoutError("worker shutdown")
            if abort:
                return {}
            report = p.stderr.read(4096)
            if self.expired or p.returncode or p.stdout.read(1):
                raise RuntimeError("worker failed or returned extra data")
            return json.loads(report)
        finally:
            self.done.set()
            self.guard.join(timeout=1)
            for stream in (p.stdin, p.stdout, p.stderr):
                stream.close()


def run(exe: Path, count: int, restart_at: int = 0, lose_ack: int = 0,
        cancel_at: int = 0, retries: int = 2) -> dict:
    if (any(type(v) is not int for v in (count, restart_at, lose_ack, cancel_at, retries))
            or not 1 <= count <= 100000 or not 0 <= retries <= 2
            or not 0 <= restart_at <= count or not 0 <= lose_ack <= count
            or not 0 <= cancel_at < count):
        raise ValueError("count, event position or retry limit")
    confirmed = 0
    restarts = 0
    sessions = []
    channel = None
    last_stamp = 0
    forced_restart = lost = False
    try:
        while confirmed < count and (not cancel_at or confirmed < cancel_at):
            seq = confirmed + 1
            stamp = seq * 100_000_000
            request = frame(1, seq, stamp, 20 + ((seq - 1) % 10) / 5, 0.04)
            for attempt in range(retries + 1):
                try:
                    if channel is None:
                        channel = Channel(exe, last=confirmed, stamp=last_stamp)
                        health = frame(3, 1)
                        expect(channel.send(health), health)
                    if seq == restart_at and not forced_restart:
                        # Stop only this invocation's dedicated child, before sending.
                        forced_restart = True
                        channel.process.kill()
                        channel.process.wait(timeout=5)
                    answer = channel.send(request)
                    if seq == lose_ack and not lost:
                        lost = True
                        answer = channel.send(request)
                    expect(answer, request)
                    confirmed = seq
                    last_stamp = stamp
                    break
                except (BrokenPipeError, TimeoutError, ConnectionResetError):
                    if channel is not None:
                        channel.close(abort=True)
                        channel = None
                    if attempt == retries:
                        raise
                    restarts += 1
        if channel is not None:
            sessions.append(channel.close())
            channel = None
    finally:
        if channel is not None and not channel.done.is_set():
            channel.close(abort=True)
    return {"status": "completed" if confirmed == count else "cancelled",
            "confirmed": confirmed, "last_stamp_ns": last_stamp,
            "restarts": restarts, "injected_ack_loss": lost,
            "final_worker": sessions[-1] if sessions else None}


def main():
    p = argparse.ArgumentParser(description="Run the private Rove worker on synthetic samples")
    p.add_argument("--exe", type=Path, required=True)
    p.add_argument("--count", type=int, default=12)
    p.add_argument("--restart-at", type=int, default=0)
    p.add_argument("--lose-ack", type=int, default=0)
    p.add_argument("--cancel-at", type=int, default=0)
    a = p.parse_args()
    if not (1 <= a.count <= 100000 and 0 <= a.restart_at <= a.count and
            0 <= a.lose_ack <= a.count and 0 <= a.cancel_at < a.count):
        p.error("invalid count or event position")
    result = run(a.exe, a.count, a.restart_at, a.lose_ack, a.cancel_at)
    print(json.dumps(result, separators=(",", ":")))
    return 0 if result["status"] == "completed" else 130


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print("link failed:", type(error).__name__, file=sys.stderr)
        sys.exit(2)
