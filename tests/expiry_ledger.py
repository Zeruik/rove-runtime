# SPDX-License-Identifier: MIT
"""Reconcile measured display transitions independently of worker totals."""
import json
import runpy
from pathlib import Path

audit = runpy.run_path(str(Path(__file__).with_name("worker_ledger.py")))["audit"]


def tail(values):
    data = sorted(values)
    return "/".join(f"{data[(len(data)*p+99)//100-1]/1e6:.3f}" for p in (95,99))


def check(row):
    surface_bytes = live = fast = 0
    paint, ack, clear = [], [], []
    for topic, size, period in (("temperature",32,1), ("humidity",24,3)):
        t = row[topic]
        captures = [(40+20*k)*1000000 for k in range(60) if k%period == 0 and not 28 <= k <= 30]
        live += t["slow"]["live"]
        fast += t["fast"]["live"]
        s = t["surface"]
        assert s["offers"] == t["slow"]["live"]
        assert s["offers"] == s["busy"]+s["replies"]+s["overwritten"]
        assert s["events"][-1][0] == "revoked"
        count = last = active = 0
        for kind, seq, stamp, end, received, committed in s["events"]:
            assert received <= committed <= row["elapsed_ns"]
            if kind in ("paint","clear"):
                assert stamp == captures[seq-1] and end == stamp+45000001
            if kind == "paint":
                assert seq > last and stamp <= committed < end
                assert not active or received < active
                last, active = seq, end
                paint.append(committed-stamp)
            elif kind == "clear":
                assert end <= received and (not active or active == end)
                ack.append(received-end)
                clear.append(committed-end)
                active = 0
                count += 1
            else:
                assert kind in ("unavailable","revoked")
                active = 0
        assert count == s["expiry_receipts"]
        assert s["bytes"] == (size+4)*s["offers"]+20*s["replies"]+size*s["payloads"]+24*count
        surface_bytes += s["bytes"]
    total = row["total_B"]
    totals = [d-a for a,b,c,d in row["ticks"] if d]
    assert len(row["ticks"]) == 60
    audit(dict(row,total_B=total-surface_bytes))
    print(row["wake"], total, fast, live, len(paint), len(ack), sum(v>0 for v in clear),
          tail(totals), tail(paint), tail(ack), tail(clear), round(row["cpu_s"]*1000,3),row["peak_B"])


if __name__=="__main__":
    for system in ("windows","linux"):
        print(system)
        rows = [json.loads(x) for x in (Path(__file__).resolve().parents[1]/"evidence"/
                f"expiry-{system}.jsonl").read_text(encoding="utf8").splitlines()]
        assert [r["wake"] for r in rows] == "ordinary poll event event poll ordinary".split()
        for data in rows:
            check(data)
