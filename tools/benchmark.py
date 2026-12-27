#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Serial native and two-process benchmarks. Outputs one JSON object per trial."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from link import Channel, expect, frame


def peak_bytes() -> int:
    if sys.platform == "linux":
        for line in Path("/proc/self/status").read_text().splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) * 1024
        raise OSError("missing VmHWM")
    if os.name != "nt":
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    import ctypes as c
    from ctypes import wintypes as w

    class Counters(c.Structure):
        _fields_ = [("cb", w.DWORD), ("faults", w.DWORD), ("peak", c.c_size_t),
                    ("rest", c.c_size_t * 7)]

    kernel = c.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = w.HANDLE
    psapi = c.WinDLL("psapi")
    psapi.GetProcessMemoryInfo.argtypes = (w.HANDLE, c.POINTER(Counters), w.DWORD)
    counts = Counters()
    counts.cb = c.sizeof(counts)
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), c.byref(counts), counts.cb):
        raise OSError("process memory")
    return counts.peak


def ipc(exe: Path, mode: str, warmup: int, count: int) -> dict:
    peak_bytes()  # Include the measurement helper's import cost in neither wall nor CPU time.
    latencies = [0] * count
    channel = Channel(exe, mode=mode, warmup=warmup)
    try:
        def roundtrip(i):
            start = time.perf_counter_ns()
            wire = frame(1, i, i * 1_000_000, 20.0 + (i % 64) / 16.0, 0.04)
            expect(channel.send(wire), wire)
            return time.perf_counter_ns() - start

        for i in range(warmup):
            roundtrip(i + 1)
        cpu_start = time.process_time()
        begin = time.perf_counter_ns()
        for i in range(count):
            latencies[i] = roundtrip(i + warmup + 1)
        wall = (time.perf_counter_ns() - begin) / 1e9
        parent_cpu = time.process_time() - cpu_start
        parent_peak = peak_bytes()
        report = channel.close()
    finally:
        if not channel.done.is_set():
            channel.close(abort=True)
    if (report["last"] != count + warmup or report["delivered"] != count + warmup
            or report["retries"] != 0 or report["status"] != "closed"):
        raise RuntimeError("unconfirmed messages")
    cpu = parent_cpu + report["cpu_s"]
    latencies.sort()
    return {"mode": "pipe_" + mode, "count": count, "warmup": warmup,
            "delivered": report["delivered"] - warmup, "dropped": 0, "rejected": 0,
            **{f"p{p}_ns": latencies[(count*p+99)//100-1] for p in (50,95,99)},
            "wall_s": wall, "cpu_s": cpu, "cpu_one_core_pct": 100*cpu/wall,
            "parent_peak_bytes": parent_peak, "child_peak_bytes": report["peak_bytes"],
            "peak_bytes": parent_peak + report["peak_bytes"], "per_second": count/wall}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--exe", required=True, type=Path)
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--local-count", type=int, default=1_000_000)
    p.add_argument("--pipe-count", type=int, default=20_000)
    p.add_argument("--single-pipe", choices=["graph","codec"], help=argparse.SUPPRESS)
    args = p.parse_args()
    if not (1 <= args.rounds <= 10 and 100 <= args.local_count <= 5_000_000 and
            100 <= args.pipe_count <= 100_000):
        p.error("count or round bounds")
    exe = args.exe.resolve(strict=True)
    if args.single_pipe:
        print(json.dumps(ipc(exe, args.single_pipe, 2000, args.pipe_count)))
        return
    version = subprocess.check_output([exe, "version"], timeout=10, text=True).strip()
    modes = ["local", "local_rvf", "pipe_codec", "pipe_graph"]
    for trial in range(1, args.rounds + 1):
        for mode in modes if trial % 2 else reversed(modes):
            if mode.startswith("pipe_"):
                # Separate Python parents keep their high-water memory independent.
                cmd = [sys.executable, "-I", "-B", __file__, "--exe", str(exe),
                       "--single-pipe", mode[5:], "--pipe-count", str(args.pipe_count)]
            else:
                cmd = [exe,"bench","--mode",mode,"--count",str(args.local_count),"--warmup","20000"]
            row = json.loads(subprocess.check_output(cmd, timeout=120))
            if not (row["mode"] == mode and row["delivered"] == row["count"] and
                    row["dropped"] == row["rejected"] == 0 and
                    0 <= row["p50_ns"] <= row["p95_ns"] <= row["p99_ns"] and
                    row["peak_bytes"] > 0 and math.isfinite(row["per_second"])):
                raise RuntimeError("invalid or incomplete benchmark")
            row.update(version=version, trial=trial, platform=sys.platform)
            print(json.dumps(row, separators=(",", ":")), flush=True)


if __name__ == "__main__":
    main()
