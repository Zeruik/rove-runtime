#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run one platform's serial queue experiment or independently check saved rows."""
from __future__ import annotations

import argparse
from collections import defaultdict
import itertools
import json
import math
import os
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys

VERSION = "0.1.0-alpha.6"
CASES = list(itertools.product(("shared","inline"), (1,4), ("next","batch16")))
# Eight rotations balance position and every directed within-block predecessor.
BASE_ORDER = (0,1,7,2,6,3,5,4)
COUNT, WARM = 4194304, 65536
CENSUS, PREP = 4096, 256


def insist(value, context):
    if not value:
        raise ValueError(context)


def plan():
    for i, case in enumerate(CASES):
        yield "census", 0, i+1, case, CENSUS, PREP
    for t in range(8):
        for index, base in enumerate(BASE_ORDER):
            yield "timing", t+1, index+1, CASES[(base+t) % 8], COUNT, WARM


def validate(row, spec, version=VERSION):
    kind, trial, pos, (store, readers, api), count, warm = spec
    required = dict(kind=kind, version=version, trial=trial, position=pos, storage=store,
                    readers=readers, api=api, burst=16, depth=16, warmup=warm, published=count,
                    delivered=count*readers, payload_bytes=32, dropped=0, rejected=0)
    for key, value in required.items():
        insist(row[key] == value, f"unexpected {key}")
    reader_sum = sum(range(1, readers+1))
    insist(row["order_sum"] == count*(2*warm+count+1)//2 * reader_sum, "order")
    insist(row["ring_bytes"] == row["depth"] * readers * row["slot_bytes"], "ring size")
    if kind == "census":
        insist(row["pressure_rounds"] == 23, "pressure rounds")
        for policy, first in (("latest",13),("reject",1)):
            expected = sum((17*i + first+j)*reader_sum for i in range(23) for j in range(5))
            insist(row["pressure_"+policy+"_sum"] == expected, "pressure order")
        insist(row["scalar_new_calls"] >= 0 and row["scalar_new_bytes"] >= 0, "allocation counts")
        return
    insist(row["histogram_bytes"] == 4194304, "timing memory changed")
    insist(0 <= row["p50_ns"] <= row["p95_ns"] <= row["p99_ns"] <= row["max_ns"], "quantiles")
    insist(row["p99_ns"] < 1048575 and 0 <= row["overflow_count"] <= count*readers//100,
           "censored quantile")
    seconds = row["wall_ns"]/1e9
    insist(seconds > 0 and row["peak_bytes"] > 0 and row["cpu_s"] >= 0, "resource counters")
    for key, expected in (("publications_s",count/seconds), ("deliveries_s",count*readers/seconds),
                          ("cpu_one_core_pct",100*row["cpu_s"]/seconds)):
        insist(math.isclose(row[key],expected,rel_tol=1e-9), key)


def run(folder: Path, output: Path):
    label = "windows" if os.name=="nt" else "wsl2" if "wsl2" in platform.release().lower() else sys.platform
    suffix = ".exe" if os.name == "nt" else ""
    flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 0
    folder = folder.resolve(strict=True)
    with output.open("x", encoding="ascii", newline="\n") as file:
        for spec in plan():
            kind, trial, pos, (store, readers, api), count, warm = spec
            command = [str(folder / (kind+suffix)), store, str(readers), api, str(count), str(warm)]
            row = json.loads(subprocess.check_output(command, timeout=60, creationflags=flags))
            row.update(platform=label, trial=trial, position=pos)
            validate(row,spec)
            print(json.dumps(row, separators=(",",":"), allow_nan=False), file=file, flush=True)
            if pos==8:
                print(label, kind, trial, "passed", flush=True)


def inspect(paths):
    by_platform = defaultdict(list)
    for path in paths:
        with path.open("r", encoding="ascii") as file:
            for line in file:
                row = json.loads(line)
                by_platform[row["platform"]].append(row)
    insist(by_platform, "empty result")
    versions = {row["version"] for rows in by_platform.values() for row in rows}
    insist(len(versions) == 1 and versions <= {VERSION, "0.1.0-alpha.4", "0.1.0-alpha.3", "0.1.0-alpha.2"}, "unknown or mixed release")
    desired = list(plan())
    for system, data in by_platform.items():
        insist(len(data)==len(desired), "incomplete or duplicate platform")
        insist(len({row["compiler"] for row in data})==1, "mixed compilers")
        groups = defaultdict(list)
        for row,spec in zip(data,desired):
            validate(row,spec, next(iter(versions)))
            groups[spec[3]].append(row)
        print(system, data[0]["compiler"], "verified",len(data),"rows")
        for store, readers, api in CASES:
            census,*rows = groups[store,readers,api]
            def med(field):
                return median(r[field] for r in rows)
            print(f"|{system}|{readers}|{store}|{api}|{med('p50_ns'):g}|{med('p95_ns'):g}|"
                  f"{med('p99_ns'):g}|{med('publications_s')/1e6:.3f}|{med('deliveries_s')/1e6:.3f}|"
                  f"{med('cpu_one_core_pct'):.1f}|{med('peak_bytes')/1048576:.2f}|"
                  f"{census['scalar_new_calls']}|{census['scalar_new_bytes']}|")
        for field, before, after, fixed in (("storage","shared","inline",("next","batch16")),
                                            ("api","next","batch16",("shared","inline"))):
            for readers in (1,4):
                for keep in fixed:
                    def series(v):
                        key=(v,readers,keep) if field=="storage" else (keep,readers,v)
                        return groups[key][1:]
                    def ratios(metric):
                        return [b[metric]/a[metric] for a,b in zip(series(before),series(after))]
                    speed=ratios("publications_s")
                    tail=ratios("p99_ns")
                    print(f"{field} {after}/{before} {readers} {keep} "
                          f"publication rate {median(speed):.3f}x ({sum(x>1 for x in speed)}/8 higher) "
                          f"p99 {median(tail):.3f}x ({sum(x<1 for x in tail)}/8 lower)")
        timings=[r for r in data if r["kind"]=="timing"]
        print("checked deliveries",sum(r["delivered"] for r in timings),
              "above histogram",sum(r["overflow_count"] for r in timings),
              "maximum ns",max(r["max_ns"] for r in timings))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--bin",type=Path,help="directory holding timing and census")
    group.add_argument("--check",type=Path,nargs="+",help="inspect sanitized JSONL in trial order")
    parser.add_argument("--out",type=Path,help="new destination for one platform's results")
    args=parser.parse_args()
    if args.bin:
        if not args.out:
            parser.error("--bin requires --out")
        run(args.bin,args.out)
    else:
        inspect(args.check)
