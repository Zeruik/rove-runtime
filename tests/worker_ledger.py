# SPDX-License-Identifier: MIT
"""Check D2 frozen typed payload ledgers. Run without -O."""
import json
from pathlib import Path
from collections import Counter


def audit(row):
    ordinary = row["mode"] == "ordinary"
    full = gaps = live = fast = requested = kept = stale = spikes = 0
    reasons = Counter()
    ages = []
    for name, period, width in (("temperature", 1, 32), ("humidity", 3, 24)):
        t = row[name]
        captures = [(40+i*20)*1000000 for i in range(60)
                    if i % period == 0 and not 28 <= i <= 30]
        n = len(captures)
        assert n == t["samples"] and n*width == t["archive_B"]
        assert t["handoff_B"] == (0 if ordinary else n*(width+4))
        full += t["archive_B"]+t["handoff_B"]
        for who in ("fast", "slow"):
            r = t[who]
            assert r["live"]+r["stale"]+r["gaps"]+r["tail"] == n
            assert 0 <= r["p95_ns"] <= r["p99_ns"] <= (18 if who == "fast" else 45)*1000000
            replies = r["live"]+r["stale"]
            if ordinary or who == "fast":
                assert r["bytes"] == replies*width
            else:
                assert (r["bytes"]-20*replies) in range(r["live"]*width, replies*width+1, width)
            full += r["bytes"]
        fast += t["fast"]["live"]
        spikes += t["fast"]["spikes"]
        live += t["slow"]["live"]
        stale += t["slow"]["stale"]
        gaps += t["slow"]["gaps"]
        seen = set()
        cost = 0
        for seq, status, capture, arrival, fallback in t["requests"]:
            assert 1 <= seq <= n and seq not in seen and captures[seq-1] == capture <= arrival
            seen.add(seq)
            requested += 1
            assert status in ("history", "evicted", "limited", "missing")
            reasons[status] += 1
            cost += 28
            if status == "history":
                assert not fallback
                ages.append((arrival-capture)/1e6)
                cost += width
            else:
                kept += fallback
        assert t["history_B"] == cost
        full += cost
    assert full == row["total_B"]
    assert requested == {"ordinary":0, "0":0, "50":(gaps+1)//2, "100":gaps}[row["mode"]]
    print(row["mode"], full, fast, spikes, live, stale, gaps, dict(reasons), kept,
          (round(min(ages), 2), round(max(ages), 2)) if ages else None)


if __name__ == "__main__":
    for os_name in ("windows", "linux"):
        print(os_name)
        path = Path(__file__).resolve().parents[1]/"evidence"/f"worker-{os_name}.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
        assert [row["mode"] for row in rows] == "ordinary 0 50 100 100 50 0 ordinary".split()
        for data in rows:
            audit(data)
