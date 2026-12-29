# SPDX-License-Identifier: MIT
"""Offline audit or one exclusive run of the N7 evidence experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

base=runpy.run_path(str(Path(__file__).with_name("recovery.py")))
check,frame,ms=base["check"],base["frame"],base["MS"]
orders={"win32":"CDDCCD","linux":"DCCDDC"}


def score(row):
    result=base["score"](row)
    demand=row["policy"]=="D"
    for name in ("fast","slow"):
        reader=row[name]
        metrics=result[name]
        expected=[]
        for i,read in enumerate(reader["reads"],1):
            note=read[4]
            if demand and note and note[4]&1 and note[4]&16:
                expected.append(i)
        check(expected==[x[0] for x in reader["fetches"]])
        metrics.update(requests=len(expected),denied=0,query_ns=[],proof_ns=None)
        for i,started,done,status,*pair in reader["fetches"]:
            check(reader["reads"][i-1][1]<=started<=done<=row["wall_ns"])
            check(status in (0,1,2,3))
            check(pair==([frame(7),frame(8)] if status==0 else []))
            metrics["denied"]+=int(status!=0)
            metrics["query_ns"].append(done-started)
            cost=32+8+48*len(pair)
            result["total"]+=cost
            metrics["extra"]+=cost
            d=metrics["recovery"]
            if d and d["tick"]==i and pair:
                d.update(proof=True,retained=[7,8],step_lag=done-800*ms,
                         unavailable=[k for k in d["skipped"] if k not in (7,8)])
        d=metrics["recovery"]
        if d and d["proof"]:
            metrics["proof_ns"]=d["step_lag"]+800*ms-reader["resume"]
        metrics["recovered"]=bool(d and d["proof"] and d["explained"]
            and d["skipped"]==[7,8,9,10] and d["ref"]==d["tick"]==11
            and metrics["injected"] and metrics["proof_ns"]<=20*ms
            and d["elapsed"]<=20*ms and 16 in metrics["cleared"] and metrics["restored"])
    return result


def run(exe,path):
    exe=exe.resolve(strict=True)
    with path.open("x",encoding="ascii",newline="\n") as f:
        for mode in orders[sys.platform]:
            row=json.loads(subprocess.check_output([exe,mode],timeout=20))
            check(row["policy"]==mode)
            row.update(os=sys.platform,archive_sha256=hashlib.sha256(
                bytes.fromhex(row.pop("archive"))).hexdigest())
            f.write(json.dumps(row,separators=(",",":"))+"\n")
            f.flush()


def report(path):
    rows=[json.loads(line) for line in path.read_text(encoding="ascii").splitlines()]
    check(len(rows)==6 and len({r["os"] for r in rows})==1)
    check("".join(r["policy"] for r in rows)==orders[rows[0]["os"]])
    return [(r,score(r)) for r in rows]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    parser.add_argument("--exe",type=Path)
    args=parser.parse_args()
    if args.exe:
        run(args.exe,args.path)
    sys.stdout.reconfigure(encoding="utf-8")
    for row,result in report(args.path):
        base["explain"](row,result)
        print("  Queries, refusals, wake to proof ns / 请求、拒绝、恢复至取证",
              sum(r["requests"] for r in (result["fast"],result["slow"])),
              sum(r["denied"] for r in (result["fast"],result["slow"])),
              result["slow"]["proof_ns"])
