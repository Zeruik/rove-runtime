# SPDX-License-Identifier: MIT
"""Check a compiled display client against the separately scored Python source."""
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from ppc4 import Display, fit, trace


def compare(exe, params, result):
    model=Display("selective",params)
    raw, expected, scores=[],[],[]
    last=None
    for row in trace(result["seed"],result["wave"],result["link"]):
        i,t=row[:2]
        if expected and expected[-1]:
            scores.append(abs(expected[-1][-1]-row[-1]))
        if i==401:
            break
        linked=not (result["link"]=="outage" and 20<=i%50<=24)
        value,hint=model.decide(row if linked else None,t+20000,t+100000)
        if linked:
            last=(i,row[-1])
        raw.append(f"{int(linked)} {row[-1] if linked else 0} {int(hint)} {value if hint else 0} {params['width']}\n")
        expected.append(None if value is None else (*last,value))
    output=subprocess.check_output([exe,"--replay"],input="".join(raw),text=True,timeout=15)
    actual=[None if line=="-" else tuple(map(float,line.split())) for line in output.splitlines()]
    if actual!=expected or math.fsum(scores)/len(scores)!=result["mae"]:
        raise ValueError("replay mismatch")


if __name__=="__main__":
    params=fit()
    cells=0
    for line in (ROOT/"evidence/ppc4.jsonl").read_bytes().splitlines():
        row=json.loads(line)
        if row["os"]=="windows" and row["policy"]=="selective":
            compare(sys.argv[1],params,row)
            cells+=1
    if cells!=36:
        raise ValueError("incomplete matrix")
    print("Matched 14400 dual-reader decisions across 36 traces")
