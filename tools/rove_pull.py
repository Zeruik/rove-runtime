# SPDX-License-Identifier: MIT
"""Single-owner RQP1 v1.0 reader for trusted local finite temperature history."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import struct
import subprocess
import sys
import threading
import time
import zlib

if __package__:
    from .rove_reader import Measurement, recording, replay, require
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from rove_reader import Measurement, recording, replay, require


def credit(generation, sequence):
    header = struct.pack("<4sBBBBQI", b"RQP1", 0, 1, 0, 0, generation, sequence)
    return header + struct.pack("<I", zlib.crc32(header))


@dataclass(frozen=True, slots=True, eq=False)
class Delivery:
    generation: int
    sample: Measurement


class Reader:
    """One immutable archive, one outstanding delivery. Explicit owner grants only."""

    def __init__(self, archive):
        self._samples = recording(archive)
        self._raw = archive
        self._generation = self._confirmed = 0
        self._pending = self._child = None
        self.sent = self.received = self.uploaded = self.echoed = 0

    @property
    def confirmed(self):
        return self._confirmed

    def connect(self, exe, generation, *, snapshot=False):
        require(type(snapshot) is bool, "snapshot_option")
        require(self._child is None and self.confirmed < len(self._samples), "session")
        require(type(generation) is int and self._generation < generation < 2**64, "generation")
        self._generation = generation
        self._child = subprocess.Popen(
            [str(Path(exe).resolve(strict=True)), "snapshot" if snapshot else "pull", str(generation), str(self.confirmed)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)

        if snapshot:
            p = self._child
            timer = threading.Timer(5, p.kill)
            timer.start()
            try:
                remaining = memoryview(self._raw)
                while remaining:
                    n = p.stdin.write(remaining)
                    if not n:
                        raise BrokenPipeError("snapshot")
                    self.uploaded += n
                    remaining = remaining[n:]
                for expected in (b"RSX1", self._raw):
                    start = 0
                    while start < len(expected):
                        block = p.stdout.read(min(65536,len(expected)-start))
                        if not block:
                            raise BrokenPipeError("snapshot_echo")
                        self.echoed += len(block)
                        require(block == expected[start:start+len(block)], "snapshot_mismatch")
                        start += len(block)
            except BaseException:
                self.close(abort=True)
                raise
            finally:
                timer.cancel()
                timer.join()

    def next(self):
        require(self._child is not None, "disconnected")
        require(self._pending is None, "confirm_first")
        if self.confirmed == len(self._samples):
            return None
        p = self._child
        request = credit(self._generation, self.confirmed+1)
        timer = threading.Timer(5, p.kill)
        timer.start()
        try:
            offset = 0
            while offset < len(request):
                n = p.stdin.write(request[offset:])
                if not n:
                    raise BrokenPipeError("request")
                self.sent += n
                offset += n
            response = bytearray()
            while len(response) < 72:
                block = p.stdout.read(72-len(response))
                if not block:
                    raise BrokenPipeError("short_reply")
                self.received += len(block)
                response.extend(block)
            start = 16+48*self.confirmed
            require(response[:24] == request, "endpoint")
            require(response[24:] == self._raw[start:start+48], "archive_mismatch")
            self._pending = Delivery(self._generation, self._samples[self.confirmed])
            return self._pending
        except BaseException:
            self.close(abort=True)
            raise
        finally:
            timer.cancel()
            timer.join()

    def confirm(self, item):
        require(item is not None and item is self._pending, "invalid_receipt")
        self._pending = None
        self._confirmed += 1

    def close(self, *, abort=False):
        """Revoke first. An unconfirmed frame may be delivered again on regrant."""
        p, self._pending, self._child = self._child, None, None
        if p is None:
            return
        try:
            if abort:
                p.kill()
            p.stdin.close()
            code = p.wait(timeout=5)
            if not abort:
                require(code == 0 and not p.stdout.read(1), "bad_shutdown")
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdout.close()
            p.stdin.close()


def fixture(exe, *args):
    """Only for the fixed-size, trusted room example."""
    return subprocess.run([str(exe), *args], stdin=subprocess.DEVNULL, capture_output=True,
                          check=True, timeout=5).stdout


def demo(exe, policy="off", cancel_at=0):
    require(policy in ("off","hold","velocity","gap") and 0 <= cancel_at <= 20, "options")
    exe = Path(exe).resolve(strict=True)
    start = time.perf_counter_ns()
    archive = fixture(exe,"archive")
    reader = Reader(archive)
    log = []
    reader.connect(exe,1)
    try:
        interrupted = False
        while True:
            before = time.perf_counter_ns()-start
            item = reader.next()
            if item is None:
                break
            received = time.perf_counter_ns()-start
            seq = item.sample.sequence
            if seq == cancel_at and not interrupted:
                reader.close()
                interrupted = True
                log.append([item.generation,seq,before,received,None])
                reader.connect(exe,2)
                continue
            reader.confirm(item)
            log.append([item.generation,seq,before,received,time.perf_counter_ns()-start])
    finally:
        reader.close()
    result = dict(schema="RQP1/1.0", archive_B=len(archive), credit_B=reader.sent,
                  reply_B=reader.received, confirmed=reader.confirmed, attempts=log,
                  ordinary_ns=time.perf_counter_ns()-start, event_B=0, copy_B=0, policy=policy)
    if policy != "off":
        events = fixture(exe,"events",policy)
        copies = fixture(exe,"copies",policy)
        view = replay(archive,events,copies,generation=1,allow_hints=policy in ("velocity","gap"))
        result.update(event_B=len(events), copy_B=len(copies),
                      history=[[e.kind,e.reference,e.at_ns,e.value] for e in view.events],
                      before_close=view.at(1907999999)[0], after_close=view.at(1908000000)[0])
    result["total_B"] = sum(result[k] for k in ("archive_B","credit_B","reply_B","event_B","copy_B"))
    result["elapsed_ns"] = time.perf_counter_ns()-start
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path, help="trusted, locally built room example")
    parser.add_argument("--policy", choices=("off","hold","velocity","gap"), default="off")
    parser.add_argument("--cancel-at", type=int, default=0, choices=range(21))
    args = parser.parse_args()
    print(json.dumps(demo(args.exe,args.policy,args.cancel_at)))
