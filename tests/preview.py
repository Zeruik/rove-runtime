#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Reconstruct simulated render decisions independently of the native scorer."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import sys

def require(cond, reason):
    if not cond:
        raise ValueError(reason)

def run(exe, scene, model, count, trace):
    cmd = [exe, "--model", model, "--scene", scene, "--count", str(count)]
    if trace:
        cmd.append("--trace")
    data = subprocess.check_output(cmd, timeout=40)
    rows = [json.loads(line) for line in data.splitlines()]
    summary = rows.pop()
    require(summary["count"] == count and summary["model"] == model and
            summary["sent_bytes"] == count*48 and summary["additional_wire_bytes"] == 0 and
            summary["observed"]+summary["lost"] == count and
            summary["received_bytes"] == summary["observed"]*48, "delivery or bandwidth")
    if not trace:
        return summary
    require(len(rows) == count, "tick count")
    history = {}
    errors = []
    last = None
    for i, row in enumerate(rows,1):
        now = i*100000000 + 5000000
        require(row["prior_c"] == last, "future value leaked into hold")
        p = row["prediction"]
        estimate = last
        if p:
            ref = history[p["source_sequence"]]
            require(model != "hold" and ref["stamp_ns"] == p["source_ns"] and
                    ref["subscriber_visible_ns"] == p["source_visible_ns"] and
                    p["source_ns"] <= p["source_visible_ns"] <= p["issued_ns"] <
                    p["target_ns"] <= now < p["expires_ns"] and
                    p["issued_ns"] <= p["subscriber_visible_ns"] <= now and
                    p["target_sequence"] == i and p["version"] == p["revision"] == 1,
                    "visibility or version")
            estimate = p["estimate_c"]
            if model == "seasonal":
                expected = history[i-40]["value_c"]
            else:
                expected = last + min(.25,max(-.25,last-history[i-2]["value_c"]))
            require(math.isclose(expected,estimate,abs_tol=1e-10),"prediction formula")
        if estimate is not None:
            errors.append(abs(estimate-row["oracle_c"]))
        v = row["observation"]
        if v:
            require(v["sequence"] == i and v["subscriber_visible_ns"] > now and
                    v["value_c"] == row["oracle_c"],"observation")
            history[i] = v
            last = v["value_c"]
        c = row["resolution"]
        if c and c["residual_c"] is not None:
            require(v and p and c["observed_sequence"] == i and math.isclose(
                v["value_c"]-estimate,c["residual_c"],abs_tol=1e-10),"correction")
    require(len(errors) == count-1 and math.isclose(sum(errors)/len(errors),
            summary["mae_c"],abs_tol=1e-10),"independent error calculation")
    if scene in ("fast","slow","veto") or model == "hold":
        require(summary["shown"] == 0,"veto or clock")
    if scene == "late" and model != "hold":
        require(summary["expired"] > 0 and not summary["matched"],"late truth")
    return history

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--exe",type=Path,required=True)
    parser.add_argument("--bench",action="store_true")
    args = parser.parse_args()
    exe = args.exe.resolve(strict=True)
    models = ["hold","trend","seasonal"]
    for scene in "periodic step mismatch irregular loss burst late fast slow veto".split():
        if args.bench:
            for trial in range(3):
                for model in models[trial:]+models[:trial]:
                    r = run(exe,scene,model,250000,False)
                    r.update(platform=sys.platform,trial=trial+1)
                    print(json.dumps(r,separators=(",",":")),flush=True)
        else:
            a,b,c = [run(exe,scene,model,600,True) for model in models]
            require(a == b == c,"observation stream changed")
            print(scene,len(a),"identical observations")
