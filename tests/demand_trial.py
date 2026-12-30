# SPDX-License-Identifier: MIT
"""Run the two fixed pairs locally. Save each row before checking it."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

CASES = {"idle": (0, 0), "sparse": (1, 1), "sparse-pair": (1, 2),
         "full": (4, 1), "full-pair": (4, 2)}
N = 65536
EXPECTED = sum((43000 + i % 97) // 2 for i in range(1, N+1))


def check(row, mode, profile):
    w, r = CASES[profile]
    expected = dict(mode=mode, profile=profile, sessions=N, requests=N*w*r,
                    calculations=N*w, hits=N*w*(r == 2), expired=N*w*2,
                    superseded=N*max(0, w-1), history_at_expiry=N*w,
                    checksum=EXPECTED*w*r)
    for key, value in expected.items():
        if row[key] != value:
            raise ValueError(f"{profile} {mode} {key}: {row[key]} vs {value}")
    latency = [row[k] for k in ("p50_ns", "p95_ns", "p99_ns")]
    if (w and not 0 <= latency[0] <= latency[1] <= latency[2]) or (not w and any(
            value is not None for value in latency)):
        raise ValueError("invalid latency")
    if row["wall_ns"] <= 0 or row["cpu_ns"] < 0 or row["peak_bytes"] <= 0:
        raise ValueError("invalid resource counters")


def main():
    exe = Path(__file__).resolve().parents[1] / "build" / "demand-3482c5a"
    exe /= "trial.exe" if sys.platform == "win32" else "trial"
    source = Path(__file__).with_suffix(".cpp")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with (exe.parent / "trial.jsonl").open("x", encoding="utf8", newline="\n") as out:
        for round_id, order in enumerate((("lazy", "prefix"), ("prefix", "lazy")), 1):
            for profile in CASES:
                for mode in order:
                    res = subprocess.run([exe, mode, profile], capture_output=True,
                                         timeout=30, text=True, check=False)
                    meta = dict(platform=sys.platform, source_sha256=digest, pair=round_id)
                    if res.returncode or res.stderr:
                        out.write(json.dumps(dict(meta, mode=mode, profile=profile,
                                                  code=res.returncode, stderr=res.stderr,
                                                  stdout=res.stdout))+"\n")
                        raise RuntimeError("trial stopped, inspect the local log")
                    row = json.loads(res.stdout)
                    out.write(json.dumps(dict(meta, **row))+"\n")
                    out.flush()
                    check(row, mode, profile)
    print("PASS 20 fresh processes, two orders, all semantic checks")


if __name__ == "__main__":
    main()
