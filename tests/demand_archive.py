# SPDX-License-Identifier: MIT
"""Offline check of the two published demand pilots. Never run the workload."""
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKLOAD = "97ca7bb7d43c59b0e2f66f31b38245d550603fa913abbe0f18863bb88249ae6c"
# Frozen 9f83692 plan. Per session: requested windows, readers, lazy and prefix checks.
PLAN = {
    "idle": (0, 0, 0, 0),
    "sparse": (1, 1, 8, 5),
    "sparse-pair": (1, 2, 10, 6),
    "full": (4, 1, 50, 29),
    "full-pair": (4, 2, 58, 33),
}
N = 65536
TOTAL = sum((21000 + seq % 97 + 22000) // 2 for seq in range(1, N + 1))
LATENCY = ("p50_ns", "p95_ns", "p99_ns")
METRICS = ("wall_ns", "cpu_ns", "peak_bytes", *LATENCY)


def verify(rows, platform):
    order = [(pair, profile, mode)
             for pair, modes in enumerate((("lazy", "prefix"), ("prefix", "lazy")), 1)
             for profile in PLAN for mode in modes]
    if len(rows) != len(order):
        raise ValueError("missing or extra run")
    paired = {}
    for key, row in zip(order, rows):
        pair, profile, mode = key
        w, readers, lazy, prefix = PLAN[profile]
        expected = dict(pair=pair, platform=platform, mode=mode, profile=profile,
                        source_sha256=WORKLOAD, sessions=N, requests=N*w*readers,
                        calculations=N*w, hits=N*w*int(readers == 2), expired=2*N*w,
                        history_at_expiry=N*w, superseded=N*max(0, w-1),
                        checksum=TOTAL*w*readers, checks=N*(lazy if mode == "lazy" else prefix),
                        store_bytes=1032)
        if set(row) != set(expected).union(METRICS):
            raise ValueError(f"{key}: unexpected schema")
        for field, want in expected.items():
            if type(row[field]) is not type(want) or row[field] != want:
                raise ValueError(f"{key}: wrong {field}")
        for metric in METRICS:
            value = row[metric]
            if not w and metric in LATENCY:
                if value is not None:
                    raise ValueError(f"{key}: idle latency")
            elif type(value) is not int or value < 0 or (not value and metric in ("wall_ns", "peak_bytes")):
                raise ValueError(f"{key}: invalid {metric}")
        if w and not row["p50_ns"] <= row["p95_ns"] <= row["p99_ns"]:
            raise ValueError(f"{key}: unordered latency")
        paired.setdefault((pair, profile), {})[mode] = row
    # Direction per pair. Ignore only the defined null latency for idle.
    counts = {}
    for metric in METRICS:
        deltas = [p["prefix"][metric] - p["lazy"][metric] for p in paired.values()
                  if p["lazy"][metric] is not None]
        counts[metric] = [sum(d > 0 for d in deltas), deltas.count(0), sum(d < 0 for d in deltas)]
    return counts


def main():
    for suffix, platform, digest in (
        ("win", "win32", "e71f573cb21a5080115c199c7d7da08f3720194a831fbbd648580cea33e89072"),
        ("debian", "linux", "113fe0908aea1548ee6134b492aef67d490a971c277dcaaa32852d3cad06412c"),
    ):
        raw = (ROOT / "evidence" / f"demand-trial-{suffix}.jsonl").read_bytes()
        counts = verify([json.loads(line) for line in raw.splitlines()], platform)
        if sha256(raw).hexdigest() != digest:
            raise ValueError(f"{suffix}: published bytes changed")
        print(json.dumps(dict(archive=suffix, processes=20, prefix_higher_equal_lower=counts)))


if __name__ == "__main__":
    main()
