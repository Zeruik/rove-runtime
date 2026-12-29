# SPDX-License-Identifier: MIT
"""Reconcile D3 with D2 accounting and derive nearest-rank batch tails."""
from pathlib import Path
import json
import runpy

audit = runpy.run_path(str(Path(__file__).with_name("worker_ledger.py")))["audit"]


def tails(values):
    if not values:
        return "none"
    data = sorted(values)
    return "/".join(f"{data[(len(data)*p+99)//100-1]/1e6:.4f}" for p in (95, 99))


for system in ("windows", "linux"):
    path = Path(__file__).resolve().parents[1]/"evidence"/f"wake-{system}.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
    assert [r["wake"] for r in rows] == ["poll", "event", "event", "poll"]
    for row in rows:
        audit(row)
        assert row["mode"] == "50" and row["idle_ns"] >= 2000000000
        assert len(row["ticks"]) == 60 and row["idle_checks"] > 0
        arrivals, wakes, work, total = [], [], [], []
        for i, (capture, arrival, wake, done) in enumerate(row["ticks"]):
            assert capture == (40+i*20)*1000000 and capture <= arrival <= row["elapsed_ns"]
            arrivals.append(arrival-capture)
            if not wake:
                assert not done
                continue
            assert arrival <= wake <= done <= row["elapsed_ns"]
            wakes.append(wake-arrival)
            work.append(done-wake)
            total.append(done-capture)
        print(system, row["wake"], "merged", 60-len(wakes), "p95/p99 ms",
              *(tails(v) for v in (arrivals, wakes, work, total)),
              "idle checks", row["idle_checks"], "idle CPU ms", row["idle_cpu_s"]*1000,
              "active CPU ms", row["cpu_s"]*1000, "peak B", row["peak_B"])
