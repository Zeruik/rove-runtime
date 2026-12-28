#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Bounded, alternated trials in the pinned, offline Linux container."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys


def validate(rows, count=2500000):
    paths = ["rove", "jazzy"]
    expected = [(i + 1, p) for i in range(6) for p in (paths[::-1] if i % 2 else paths)]
    if [(r["pair"], r["path"]) for r in rows] != expected:
        raise ValueError("expected six complete counterbalanced pairs")
    if len({r["object_bytes"] for r in rows}) != 1:
        raise ValueError("message size mismatch")
    for r in rows:
        if set(r) != set("pair path count warmup verified object_bytes p50_ns p95_ns p99_ns "
                         "throughput cpu_pct peak_bytes cpu_s wall_s missing duplicates".split()):
            raise ValueError("unexpected fields")
        if not all(type(v) in (int, float) and math.isfinite(v) and v >= 0 for k,v in r.items()
                   if k != "path"):
            raise ValueError("numeric field")
        if not (r["count"] == r["verified"] == count and r["warmup"] == 20000 and
                r["missing"] == r["duplicates"] == 0 and r["peak_bytes"] > 0 and
                r["object_bytes"] > 0 and 0 < r["p50_ns"] <= r["p95_ns"] <= r["p99_ns"] and
                r["wall_s"] > 0 and r["cpu_s"] > 0 and
                math.isclose(r["throughput"],r["count"]/r["wall_s"],rel_tol=1e-8) and
                math.isclose(r["cpu_pct"],r["cpu_s"]*100/r["wall_s"],rel_tol=1e-8)):
            raise ValueError("sample count or resource mismatch")


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--verify":
        root = Path(__file__).resolve().parents[1]/"evidence"
        for filename,n in (("paired-short.jsonl",500000),("paired-161402879397.jsonl",2500000),("paired-161404201344.jsonl",2500000)):
            rows = [json.loads(s) for s in (root/filename).read_text().splitlines()]
            validate(rows,n)
            print("verified",filename,len(rows),sum(r["verified"] for r in rows))
        return
    if (sys.platform != "linux" or os.geteuid() == 0 or set(os.listdir("/sys/class/net")) != {"lo"}
            or os.environ.get("ROS_DISTRO") != "jazzy" or len(sys.argv) != 2):
        raise SystemExit("unprivileged, isolated Jazzy comparison only")
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{cpu})
    info = Path("/proc/cpuinfo").read_text()
    model = next(s.split(":",1)[1].strip() for s in info.splitlines() if s.startswith("model name"))
    print("One pinned logical processor", model, flush=True)
    exe = Path(sys.argv[1]).resolve(strict=True)
    rows = []
    for pair in range(1,7):
        for name in (("rove","jazzy") if pair % 2 else ("jazzy","rove")):
            result = subprocess.run([exe,name],check=True,timeout=25,capture_output=True,text=True)
            if result.stderr:
                print(result.stderr[-1200:],file=sys.stderr)
            r = json.loads(result.stdout)
            if name != r["path"]:
                raise ValueError("unexpected process output")
            r["pair"] = pair
            rows.append(r)
            print("PAIRED",json.dumps(r,separators=(",",":")),flush=True)
    validate(rows)
    print("Validated 6 pairs",sum(r["verified"] for r in rows),"deliveries")


if __name__ == "__main__":
    main()
