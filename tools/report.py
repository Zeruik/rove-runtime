#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate complete paired trials and derive the documentation and viewer table."""
import argparse
import json
from pathlib import Path
from statistics import median
import math

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT/"VERSION").read_text().strip()
MODES = ("local","local_rvf","pipe_codec","pipe_graph")
PLATFORMS = {"win32":"Windows","linux":"Linux WSL 2"}
KEYS = set("mode count warmup delivered dropped rejected p50_ns p95_ns p99_ns wall_s cpu_s "
           "cpu_one_core_pct peak_bytes per_second version trial platform".split())


def validate(rows, version=VERSION):
    seen = set()
    for r in rows:
        mode = r["mode"]
        pipe = mode.startswith("pipe_")
        identity = (r["platform"], mode, r["trial"])
        expected = KEYS | ({"parent_peak_bytes","child_peak_bytes"} if pipe else set())
        if set(r) != expected or identity in seen or r["version"] != version:
            raise ValueError("unexpected fields, duplicate or wrong version")
        seen.add(identity)
        if not all(type(r[k]) in (int,float) and math.isfinite(r[k]) and r[k] >= 0
                   for k in expected - {"mode","platform","version"}):
            raise ValueError("invalid numeric field")
        if not (r["count"] == r["delivered"] == (30000 if pipe else 2000000) and
                r["warmup"] == (2000 if pipe else 20000) and
                r["dropped"] == r["rejected"] == 0 and r["p50_ns"] <= r["p95_ns"] <= r["p99_ns"] and
                r["peak_bytes"] > 0 and r["wall_s"] > 0 and
                math.isclose(r["count"]/r["wall_s"],r["per_second"],rel_tol=1e-8) and
                math.isclose(r["cpu_s"]*100/r["wall_s"],r["cpu_one_core_pct"],rel_tol=1e-8)):
            raise ValueError("inconsistent sample, time or resource accounting")
        if pipe and r["parent_peak_bytes"] + r["child_peak_bytes"] != r["peak_bytes"]:
            raise ValueError("peak accounting")
    if seen != {(host,m,i) for host in PLATFORMS for m in MODES for i in range(1,6)}:
        raise ValueError("incomplete matrix")


def summarize(rows):
    out = []
    for osname, platform in PLATFORMS.items():
        for mode in MODES:
            group = [r for r in rows if r["platform"] == osname and r["mode"] == mode]
            def mid(name):
                return median(r[name] for r in group)
            p99 = [r["p99_ns"]/1000 for r in group]
            out.append({"platform":platform,"mode":mode,
                        "us":[mid("p"+p+"_ns")/1000 for p in ("50","95","99")],
                        "throughput":round(mid("per_second")),"cpu":round(mid("cpu_one_core_pct"),1),
                        "mib":round(mid("peak_bytes")/2**20,2),
                        "p99_range":[min(p99),max(p99)],"confirmed":sum(r["delivered"] for r in group)})
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--import-trials", type=Path, nargs=2, metavar=("WINDOWS","LINUX"))
    args = p.parse_args()
    archive = ROOT/"evidence"/"trials.jsonl"
    paths = args.import_trials or [archive]
    rows = [json.loads(line) for path in paths for line in path.read_text(encoding="utf-8-sig").splitlines()]
    # Historical tables keep their measured version. New imports must match the build.
    version = VERSION if args.import_trials or not rows else rows[0]["version"]
    if version not in (VERSION, "0.1.0-alpha.2"):
        raise ValueError("unsupported trial version")
    validate(rows, version)
    summary = summarize(rows)
    table = ["|Platform|Path|p50 µs|p95 µs|p99 µs|p99 span µs|msg/s|CPU %|MiB|Delivered|",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in summary:
        row = [r["platform"],r["mode"],*(f"{v:.3f}" for v in r["us"]),
               "–".join(f"{v:.3f}" for v in r["p99_range"]),f'{r["throughput"]:,}',
               f'{r["cpu"]:.1f}',f'{r["mib"]:.2f}',f'{r["confirmed"]:,}']
        table.append("|"+"|".join(row)+"|")
    js = "// Derived by tools/report.py from evidence/trials.jsonl\nconst trialMedians = " + \
         json.dumps(summary,indent=2) + ";\n"
    tab = "\n".join(table)+"\n"
    outputs = {ROOT/"site"/"results.js":js, ROOT/"evidence"/"medians.md":tab}
    if args.import_trials:
        archive.parent.mkdir(exist_ok=True)
        outputs[archive] = "".join(json.dumps(r, separators=(",",":"))+"\n" for r in rows)
        for path, data in outputs.items():
            path.write_text(data,encoding="utf-8",newline="\n")
    elif any(path.read_text(encoding="utf-8") != data for path,data in outputs.items()):
        raise ValueError("published summaries do not match the trial archive")
    print(tab.replace('µ','u').replace('–','-'))
    print("confirmed",sum(r["delivered"] for r in rows),"trials",len(rows))


if __name__ == "__main__":
    main()
