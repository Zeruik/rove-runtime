#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent synthetic software display. No device, socket or external dependency."""
import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
clock = time.perf_counter_ns
AGE = 45_000_001
POLICIES = {"owner": None, "deadline": 0, "early": 5_000_000}


class Display:
    """One session. The read-only sampler cannot clear or refresh an expired cell."""
    def __init__(self, epoch, policy):
        self.epoch = epoch
        self.margin = POLICIES[policy]
        self.lock = threading.Condition()
        self.stop = threading.Event()
        self.cells = {"t": None, "h": None}
        self.high = {"t": 0, "h": 0}
        self.events = []
        self.samples = []
        self.error = False
        self.threads = []
        try:
            for fn in (self._sample, self._guard):
                if fn == self._guard and self.margin is None:
                    continue
                thread = threading.Thread(target=self._run, args=(fn,))
                thread.start()
                self.threads.append(thread)
        except BaseException:
            self.close()
            raise

    def now(self):
        return clock()-self.epoch

    def _run(self, fn):
        try:
            fn()
        except BaseException:
            with self.lock:
                self.error = True
                self.stop.set()
                self.cells = {"t": None, "h": None}
                self.lock.notify_all()

    def _write(self, topic, value, why):
        old = self.cells[topic]
        lo = self.now()
        self.cells[topic] = value
        hi = self.now()
        self.events.append([why, topic, old[0] if old else 0, value, lo, hi])

    def paint(self, topic, seq, stamp, end, value):
        with self.lock:
            if self.stop.is_set():
                return False
            if (seq <= self.high[topic] or stamp < 0 or end != stamp+AGE or
                    not math.isfinite(value) or stamp > self.now()):
                raise ValueError("bad synthetic frame")
            self.high[topic] = seq
            if self.now() >= end-(self.margin or 0):
                self._write(topic, None, "refused")
                self.lock.notify_all()
                return False
            self._write(topic, (seq, stamp, end, value), "paint")
            self.lock.notify_all()
            return True

    def blank(self, topic):
        with self.lock:
            if not self.stop.is_set():
                self._write(topic, None, "owner")
                self.lock.notify_all()

    def _guard(self):
        with self.lock:
            while not self.stop.is_set():
                pending = [(v[2]-self.margin, k) for k, v in self.cells.items() if v]
                if not pending:
                    self.lock.wait()
                    continue
                target, topic = min(pending)
                left = target-self.now()
                if left > 0:
                    self.lock.wait(left/1e9)
                else:
                    self._write(topic, None, "guard")

    def snapshot(self):
        # Actual visible values. No access-time masking or clock-based predicate.
        with self.lock:
            return self.cells["t"], self.cells["h"]

    def _sample(self):
        while not self.stop.is_set():
            lo = self.now()
            a, b = self.snapshot()
            hi = self.now()
            self.samples.append([lo, hi, a[0] if a else 0, b[0] if b else 0])
            if len(self.samples) >= 5000:
                raise RuntimeError("observer_limit")
            self.stop.wait(.002)

    def close(self, why="cancel"):
        with self.lock:
            if not self.stop.is_set():
                for topic in self.cells:
                    self._write(topic, None, why)
                self.stop.set()
                self.lock.notify_all()
        for thread in self.threads:
            thread.join()
        if self.error:
            raise RuntimeError("display_failed")


def exchange(child, counts):
    brackets = []
    for _ in range(8):
        lo = clock()
        child.stdin.write(b"sync\n")
        child.stdin.flush()
        reply = child.stdout.readline(128)
        hi = clock()
        counts["sync"] += 5+len(reply)
        kind, absolute = reply.split()
        if kind != b"S":
            raise ValueError("sync")
        brackets.append((lo-int(absolute), hi-int(absolute)))
    return brackets


def session(cmd, policy, factory=Display):
    counts = dict(sync=0, frames=0, control=0, report=0)
    cpu = time.process_time_ns()
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        # Bound only this experiment's own child if its protocol stalls.
        timer = threading.Timer(12, child.kill)
        timer.start()
        screen = None
        try:
            before = exchange(child, counts)
            epoch_line = child.stdout.readline(128)
            counts["control"] += len(epoch_line)
            kind, epoch = epoch_line.split()
            if kind != b"O":
                raise ValueError("epoch")
            base = max(low for low, _ in before)
            screen = factory(int(epoch)+base, policy)
            blocks = {}
            while True:
                raw = child.stdout.readline(131072)
                if not raw:
                    raise EOFError("renderer disconnected")
                if raw.startswith(b"{"):
                    counts["report"] += len(raw)
                    report = json.loads(raw)
                    break
                fields = raw.decode("ascii").split()
                kind, topic = fields[:2]
                if topic not in ("t", "h"):
                    raise ValueError("topic")
                if kind == "B":
                    counts["control"] += len(raw)
                    blocks[topic] = list(map(int, fields[2:]))
                elif kind == "P" and len(fields) == 6:
                    counts["frames"] += len(raw)
                    screen.paint(topic, *map(int, fields[2:5]), float(fields[5]))
                elif kind == "C" and len(fields) == 2:
                    counts["frames"] += len(raw)
                    screen.blank(topic)
                else:
                    raise ValueError("frame")
            screen.close()
            after = exchange(child, counts)
            if child.wait(timeout=3) or child.stdout.read(1):
                raise RuntimeError("renderer exit")
        finally:
            timer.cancel()
            timer.join()
            if child.poll() is None:
                child.kill()
            if screen is not None:
                screen.close("disconnect")
    if screen.snapshot() != (None, None):
        raise RuntimeError("display not closed")
    return dict(policy=policy, child=report, pipe_B=counts,
                total_B=report["total_B"]+sum(counts.values()), blocks=blocks,
                clock_ns=[[[a-base,b-base] for a,b in group] for group in (before,after)],
                resolution_ns=math.ceil(time.get_clock_info("perf_counter").resolution*1e9),
                parent_cpu_ns=time.process_time_ns()-cpu,
                writes=screen.events, samples=screen.samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transport", choices=("ordinary","poll","event"))
    parser.add_argument("policy", choices=POLICIES)
    name = "rove-worker"+(".exe" if os.name=="nt" else "")
    parser.add_argument("--exe", type=Path, default=ROOT/"bin"/name)
    args = parser.parse_args()
    exe = args.exe.resolve(strict=True)
    if exe.name != name or not (exe == ROOT/"bin"/name or exe.is_relative_to(ROOT/"build")):
        parser.error("use the reviewed project build or matching installed worker")
    flags = ["ordinary"] if args.transport == "ordinary" else ["50","--"+args.transport]
    row = session([str(exe),*flags,"--frames"],args.policy)
    topics = [row["child"][name] for name in ("temperature","humidity")]
    row["display_state"] = "closed"
    row["slow_missed"] = sum(t["samples"]-t["slow"]["live"] for t in topics)
    row["late_renderer_clears"] = sum(e[0]=="clear" and e[5]>e[3] for t in topics
                                      for e in t["surface"]["events"])
    row["strict_gate"] = "failed" if row["slow_missed"] or row["late_renderer_clears"] else "unverified"
    print(json.dumps(row,separators=(",",":"),allow_nan=False))


if __name__ == "__main__":
    main()
