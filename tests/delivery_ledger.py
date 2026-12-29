# SPDX-License-Identifier: MIT
"""Reconcile the eight frozen v1 runs from an independent tick ledger."""
import json
from pathlib import Path


def expected(period):
    active = [i for i in range(60) if i % period == 0 and i not in (28, 29, 30)]
    pending = []
    lost = late = recovered = 0
    for tick in range(60):
        if tick in active:
            pending.append(tick)
        if tick in (*range(9, 20), *range(27, 30), *range(35, 43)) or not pending:
            continue
        lost += len(pending) - 1
        recovered += len(pending[-8:]) - 1
        late += (tick - pending[-1]) * 20 > 45
        pending.clear()
    return len(active), lost, recovered, late


def check(row):
    ext = row["mode"] == "v1"
    total = 0
    for name, period, size in (("temperature", 1, 32), ("humidity", 3, 24)):
        n, lost, recovered, late = expected(period)
        group = row[name]
        assert group["samples"] == n and group["archive_B"] == size*n
        assert group["handoff_B"] == size*n*ext
        total += size*n*(1+ext)
        for who in ("fast", "slow"):
            r = group[who]
            slow = who == "slow"
            assert r["overwritten"] == lost*slow and r["stale"] == late*slow
            assert r["live"] == n-(late+lost)*slow
            assert r["spikes"] == (0 if slow else 2)
            assert r["history"] == recovered*slow*ext
            assert r["outside"] == (lost-recovered)*slow*ext
            assert 0 <= r["p95_ns"] <= r["p99_ns"] <= (45 if slow else 18)*1000000
            payload = (n-lost*slow)*(size+20*ext)
            if slow and ext:
                payload += lost*28 + (recovered-late)*size
            assert r["bytes"] == payload
            total += payload
    assert row["total_B"] == total and row["peak_B"] > 0 and row["cpu_s"] >= 0


for os_name in ("windows", "linux"):
    file = Path(__file__).resolve().parents[1]/"evidence"/f"delivery-{os_name}.jsonl"
    rows = [json.loads(line) for line in file.read_text(encoding="utf8").splitlines()]
    assert [r["mode"] for r in rows] == ["ordinary", "v1", "v1", "ordinary"]
    for result in rows:
        check(result)
    print(os_name, "archive, receipts, gaps, timing bounds and ledger reconciled")
