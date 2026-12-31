# SPDX-License-Identifier: MIT
"""Read-only check. Independently reconstruct the fixed service, order and promotion rule."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {"idle": (0, 0, 0, 0), "sparse": (1, 1, 8, 5), "sparse-pair": (1, 2, 10, 6),
            "full": (4, 1, 50, 29), "full-pair": (4, 2, 58, 33)}
N = 65536
SUM = sum((21000 + i % 97 + 22000) // 2 for i in range(1, N+1))
TIMES = ("p50_ns", "p95_ns", "p99_ns")
METRICS = ("wall_ns", "cpu_ns", "peak_bytes", *TIMES)
LAYOUTS = ("clear", "first")


def require(test, why):
    if not test:
        raise ValueError(why)


def encode(obj):
    return (json.dumps(obj, separators=(",", ":")) + "\n").encode()


def check_setup(meta):
    for path, key in (("docs/DEMAND-INIT-PLAN.md", "plan_sha256"),
                      ("tests/demand_init.py", "runner_sha256"), ("tests/demand_slots.cpp", "guard_sha256"),
                      ("tests/demand_trial.cpp", "trial_sha256")):
        require(sha256((ROOT / path).read_bytes()).hexdigest() == meta[key], key)
    require((meta["sessions"], meta["warmup"], meta["latency_buffer_bytes"]) == (N, 128, 8*8*N),
            "dimensions")
    left, right = (meta["layouts"][k] for k in LAYOUTS)
    require(left["binary_sha256"] != right["binary_sha256"], "same executable")
    src = (ROOT / "src/experimental/rove/derived_result.hpp").read_bytes()
    changed = src.replace(b"archive{};", b"archive;")
    require(len(src) == len(changed)+2 and sha256(src).hexdigest() == left["header_sha256"]
            and sha256(changed).hexdigest() == right["header_sha256"], "header difference")
    require(left["regressions"] == right["regressions"], "different regressions")
    reg = left["regressions"]
    require({k: v["lines"] for k, v in reg.items()} ==
            {"demand_slots": 1, "first_result": 8, "derived_result": 46, "mean_contract": 44},
            "missing regression output")
    lesson = json.loads((ROOT / "evidence/first-result-debian.jsonl").read_bytes())
    require(reg["first_result"]["checked_sha256"] == lesson["stdout_sha256"], "lesson changed")
    slots = dict(sessions=64, checked_commits=256, forbidden_reads=1856,
                 input_bytes=32, record_bytes=160, store_bytes=1032)
    require(reg["demand_slots"]["checked_sha256"] == sha256(encode(slots)).hexdigest(), "slots")


def verify(meta, rows):
    check_setup(meta)
    require(len(rows) == 160, "incomplete or extra cells")
    order = []
    values = {}
    for i, row in enumerate(rows):
        cycle, offset = divmod(i, 20)
        index, pos = divmod(offset, 4)
        profile = list(PROFILES)[index if cycle < 4 else 4-index]
        arm = "ABCD"[(cycle + (0, 1, 3, 2)[pos]) % 4]
        key = (cycle+1, arm, profile)
        order.append(key)
        require(set(row) == {"round", "arm", "exit", "stderr_bytes", "result"}
                and type(row["round"]) is int and row["round"] == cycle+1 and row["arm"] == arm
                and type(row["exit"]) is int and row["exit"] == 0
                and type(row["stderr_bytes"]) is int and row["stderr_bytes"] == 0, str(key))
        r = row["result"]
        windows, readers, lazy, prefix = PROFILES[profile]
        expected = dict(profile=profile, mode="lazy" if arm in "AB" else "prefix",
                        sessions=N, requests=N*windows*readers, calculations=N*windows,
                        hits=N*windows*int(readers == 2), checks=N*(lazy if arm in "AB" else prefix),
                        history_at_expiry=N*windows, expired=2*N*windows,
                        superseded=N*max(windows-1, 0), checksum=SUM*windows*readers, store_bytes=1032)
        require(set(r) == set(expected).union(METRICS), f"{key} fields")
        for k, value in expected.items():
            require(type(r[k]) is type(value) and r[k] == value, f"{key} {k}")
        for k in METRICS:
            if not windows and k in TIMES:
                require(r[k] is None, "latency without request")
            else:
                require(type(r[k]) is int and r[k] >= 0, f"{key} {k}")
        require(r["wall_ns"] > 0 and r["peak_bytes"] > 0, "missing counter")
        if windows:
            require(r["p50_ns"] <= r["p95_ns"] <= r["p99_ns"], "latencies")
        values[key] = r
    require(sha256(encode(order)).hexdigest() == meta["schedule_sha256"], "order changed")
    return values


def changes(values, profile, base, test):
    report = {}
    failed = []
    for metric in METRICS:
        if metric in TIMES and profile == "idle":
            continue
        a, b = ([values[n, arm, profile][metric] for n in range(1, 9)] for arm in (base, test))
        if not all(a) or not all(b):
            report[metric] = None
            failed.append(metric)
            continue
        deltas = [Fraction(100*(y-x), x) for x, y in zip(a, b)]
        lower = sum(d < 0 for d in deltas)
        med = median(deltas)
        report[metric] = [round(float(f), 3) for f in (min(deltas), med, max(deltas))] + [lower]
        if metric in ("wall_ns", "cpu_ns"):
            if med > -5 or lower < 7:
                failed.append(metric)
        elif med > 0:
            failed.append(metric)
    return dict(pair=base+test, profile=profile, delta_pct_min_median_max_lower=report,
                blockers=failed if (base+test) in ("AB", "CD") else None)


def review(meta, rows):
    data = verify(meta, rows)
    results = [changes(data, p, a, b) for a, b in ("AB", "CD", "AC", "BD") for p in PROFILES]
    passed = sum(x["blockers"] == [] for x in results)
    return results + [dict(processes=len(data), qualifying_cells=passed, required_cells=10,
                           review_default=passed == 10)]


if __name__ == "__main__":
    if sys.argv[1:] == ["--local"]:
        root = ROOT / "build/demand-init-4ec77c2"
        setup, raw = root / "setup.json", root / "timing.jsonl"
    elif len(sys.argv) == 1:
        setup = ROOT / "evidence/demand-init-setup.json"
        raw = ROOT / "evidence/demand-init-debian.jsonl"
    else:
        sys.exit("use no arguments for published evidence or --local for your new run")
    for item in review(json.loads(setup.read_bytes()), [json.loads(x) for x in raw.read_bytes().splitlines()]):
        print(json.dumps(item, separators=(",", ":")))
