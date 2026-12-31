# SPDX-License-Identifier: MIT
"""Independent, read-only replay of the full-pair diagnostic. No compiler required."""
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT/"evidence"
N = 65536
REQUESTS = 8*N
CHECKSUM = 8*sum((43000+s%97)//2 for s in range(1, N+1))
PCTS = ("p50_ns", "p95_ns", "p99_ns")
MODES = ("lazy", "prefix")


def check(ok, why):
    if not ok:
        raise ValueError(why)


def lines(data):
    return [json.loads(x) for x in data.splitlines()]


def check_probe(rows):
    check(len(rows) == 4, "four clock batches")
    for i, row in enumerate(rows, 1):
        check(set(row) == {"round", "pairs", "nominal_ns", "zero", "min_positive_ns",
                           "max_ns", *PCTS} and all(type(v) is int for v in row.values()),
              "clock fields")
        check(row["round"] == i and row["pairs"] == REQUESTS and 0 <= row["zero"] < REQUESTS
              and 0 < row["nominal_ns"] == rows[0]["nominal_ns"] and 0 < row["min_positive_ns"] <= row["max_ns"]
              and 0 <= row["p50_ns"] <= row["p95_ns"] <= row["p99_ns"] <= row["max_ns"], "clock data")


def names(m):
    return ["clear", "first", "clear-48" if m == "lazy" else "clear-32",
            "first-16" if m == "lazy" else "first-32", "clear-empty", "first-empty"]


def check_meta(meta):
    check(meta["base"] == "4ac28c078b1237266d31302de829c7e3525d5016", "different source")
    expected = {"docs/DEMAND-TAIL-PLAN.md", "evidence/demand-init-setup.json",
                "evidence/demand-init-debian.jsonl", "tests/demand_init.py", "tests/demand_trial.cpp",
                "tests/demand_tail_controls.cpp", "tests/demand_tail.py", "tests/demand_tail_review.py"}
    check(set(meta["sources"]) == expected, "source set")
    for path in expected:
        check(sha256((ROOT/path).read_bytes()).hexdigest() == meta["sources"][path], path)
    old = json.loads((ARCHIVE/"demand-init-setup.json").read_bytes())
    for k in ("compiler", "flags", "arch"):
        check(old[k] == meta[k], k)
    binaries = meta["images"]
    check(set(binaries) == set(names("lazy")+names("prefix")), "image set")
    for h in ("clear", "first"):
        check(binaries[h]["binary_sha256"] == old["layouts"][h]["binary_sha256"], "old binary")
        a, b = (meta["objects"][name] for name in (h, h+"-empty"))
        check((a["real"], a["constant"], b["real"], b["constant"]) == (14, 0, 0, 14), "clock count")
        placed = meta["objects"][h+"-placed"]
        check((placed["real"],placed["constant"]) == (14,0), "placement calls")
        for k in ("text_dump_sha256", "normalized_reloc_sha256"):
            check(a[k] == b[k] == placed[k], "object " + k)
    for m in MODES:
        k = 16 if m == "lazy" else 32
        a, b, c, d, e, f = (binaries[x] for x in names(m))
        check(len(a[m]) == 7 and len(set(a[m])) == 7 and a[m] == d[m] == e[m]
              and [n-k for n in a[m]] == b[m] == f[m] and [n+64 for n in b[m]] == c[m],
              "placement " + m)
        check(len(a["outer"]) == 4 and all(z["outer"] == a["outer"] for z in (b,c,d,e,f)),
              "wall clock sites")


def unpack(rows, control):
    # Independently reconstruct the four interleaved middle ranks and alternating ends.
    check(len(rows) == (16 if control else 48), "incomplete or extra processes")
    data = {m: {} for m in MODES}
    for i, row in enumerate(rows):
        group, col = divmod(i, 4 if control else 6)
        r, side = divmod(group, 2)
        m = MODES[(r+side) % 2]
        if control:
            a = "AB"[(col//2+r) % 2]
        elif col in (0, 5):
            a = "EF"[int(r in (1, 2)) ^ int(col == 5)]
        else:
            a = "ABCD"[(r+(0, 1, 3, 2)[col-1]) % 4]
        check(set(row) == {"block","arm","image","exit","stderr_bytes","request_clock","result"}
              and type(row["block"]) is int and row["block"] == r+1 and row["arm"] == a
              and row["image"] == names(m)[ord(a)-65] and row["request_clock"] ==
              ("constant" if a in "EF" else "steady") and type(row["exit"]) is int
              and type(row["stderr_bytes"]) is int and row["exit"] == row["stderr_bytes"] == 0,
              "wrong process/order at " + str(i+1))
        v = row["result"]
        expected = dict(mode=m, profile="full-pair", sessions=N, requests=REQUESTS,
                        calculations=4*N, hits=4*N, checks=N*(58 if m=="lazy" else 33),
                        history_at_expiry=4*N, superseded=3*N, expired=8*N, store_bytes=1032,
                        checksum=CHECKSUM)
        check(set(v) == set(expected).union(PCTS, ("wall_ns","cpu_ns","peak_bytes"))
              and all(type(v[k]) is type(x) and v[k] == x for k, x in expected.items()),
              "unequal service at " + str(i+1))
        check(all(type(v[k]) is int and v[k] > 0 for k in ("wall_ns","cpu_ns","peak_bytes"))
              and all(type(v[k]) is int for k in PCTS)
              and 0 <= v["p50_ns"] <= v["p95_ns"] <= v["p99_ns"], "counter")
        if a in "EF":
            check(v["p99_ns"] == 0, "constant clock sentinel")
        else:
            check(v["p99_ns"] > 0, "real request timer")
        data[m].setdefault(a, []).append(v)
    return data


def previous():
    data = lines((ARCHIVE/"demand-init-debian.jsonl").read_bytes())
    check(len(data) == 160, "old archive length")
    cells = {(x["round"],x["arm"]):x["result"]["p99_ns"] for x in data
             if x["result"]["profile"] == "full-pair"}
    check(len(cells) == 32, "old pairs")
    return {m: median(cells[n,b]-cells[n,a] for n in range(1,9))
            for m,(a,b) in zip(MODES,("AB","CD"))}


def report(meta, clock, controls, trials=None):
    check_meta(meta)
    check_probe(clock)
    nominal = clock[0]["nominal_ns"]
    same = unpack(controls, True)
    old = previous()
    result = {}
    matrix = unpack(trials, False) if trials is not None else None
    for m in MODES:
        d = same[m]
        variation = [d[a][i+1]["p99_ns"]-d[a][i]["p99_ns"] for a in "AB" for i in (0,2)]
        floor = max(map(abs, variation))
        threshold = max(nominal, floor)
        item = dict(previous_ns=old[m], self_AA_BB_ns=variation, observed_max_abs_ns=floor,
                    old_scale_resolved=old[m] > threshold)
        result[m] = item
        if matrix is None:
            continue
        d = matrix[m]
        check(all(len(v) == 4 for v in d.values()), "four per arm")
        diffs = {}
        for pair in ("BA", "DA", "BC", "CA", "DB", "DC"):
            x, y = pair
            delta = [i["p99_ns"]-j["p99_ns"] for i, j in zip(d[x], d[y])]
            mid = median(delta)
            diffs[pair] = dict(ns=delta, median_ns=mid, distinguishable=abs(mid)>threshold
                               and (min(delta)>0 or max(delta)<0))
        item["p99"] = diffs
        item["position_screen"] = (item["old_scale_resolved"]
            and all(diffs[p]["distinguishable"] for p in ("BA","CA","DB"))
            and diffs["CA"]["median_ns"] > 0 > diffs["DB"]["median_ns"]
            and diffs["BA"]["median_ns"] > max(abs(diffs[p]["median_ns"]) for p in ("DA","BC")))
        item["cost_ns_per_request"] = {}
        for x, y in ("AE","BF"):
            diff = {}
            for k in ("wall_ns","cpu_ns"):
                ns = [(i[k]-j[k])/REQUESTS for i, j in zip(d[x],d[y])]
                diff[k] = dict(paired=[round(v,4) for v in ns], median=round(median(ns),4))
            item["cost_ns_per_request"][x+y] = diff
    return result


def inspect(out=None, calibration_only=False):
    def read(public, private):
        return ((ARCHIVE/public) if out is None else (out/private)).read_bytes()
    meta = json.loads(read("demand-tail-setup.json", "setup.json"))
    clock = lines(read("demand-tail-clocks-debian.jsonl","clock.out"))
    same = lines(read("demand-tail-self-debian.jsonl","self.jsonl"))
    trials = None if calibration_only else lines(read("demand-tail-cells-debian.jsonl","cells.jsonl"))
    return report(meta, clock, same, trials)


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--local"]):
        sys.exit("no arguments for published evidence, --local for new measurements")
    print(json.dumps(inspect(ROOT/"build/demand-tail-phase-4ac28c0" if sys.argv[1:] else None),indent=2))
