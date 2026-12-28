# SPDX-License-Identifier: MIT
"""Run the preregistered two-reader trial once or independently rescore JSONL."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

MODES = ("ordinary", "hold", "velocity", "floor", "fallback", "delta")
MS = 1_000_000
SHA = "abbd2a6d188edf4625963577ebfe143bf909eb8637e196ba0e2ad3743b17cb21"


def check(ok):
    if not ok:
        raise ValueError("display experiment invariant")


def check_reader(mode, name, r):
    slow = name == "slow"
    connected = [i for i in range(1,20) if i != 5 and not (slow and 13 <= i <= 16)]
    sparse = [1,3,6,8,12,17 if slow else 16]
    ids = [] if mode=="floor" else connected if mode in ("ordinary","fallback") else sparse
    check(r["mask"] == sum(1 << i for i in ids) and r["payload"] == len(ids)*48)
    check(r["control"] == dict(hold=576, velocity=864, floor=144, fallback=144).get(mode,0))
    check(r["hints"] == r["corrections"] == (2 if mode=="velocity" else 0))
    check(r["reject"] == (mode=="floor") and r["fallback"] == (mode=="fallback"))
    check(len(r["decisions"]) == 19)
    late, empty, wrong, missed, absent, good, delay = [], [], [], [], [], [], []
    last = 0
    for i,(at,ref,value) in enumerate(r["decisions"],1):
        if at == 0:
            check(not ref and not value)
            absent.append(i)
        else:
            check(last <= at < 1950*MS and at >= (100*i+8)*MS)
            last = at
            dt = at - i*100*MS
            delay.append(dt)
            src = max([s for s in ids if s<=i], default=0)
            expected = src if src and at-src*100*MS<=350*MS else 0
            check(ref == expected)
            if dt > 20*MS:
                late.append(i)
            if not ref:
                check(not value)
                empty.append(i)
            else:
                check(value == (20+ref/8 if ref<=7 else 23))
                if abs(value-(20+i/8 if i<=7 else 23)) > .25:
                    wrong.append(i)
                elif dt <= 20*MS and (i!=8 or ref==8):
                    good.append(i)
        if i==8 and i not in good:
            missed.append(i)
    if slow:
        for (stamp,ref),target in zip(r["probes"],(1160,1560)):
            check(stamp >= target*MS)
            src = max([s for s in ids if s*100 < target],default=0)
            check(ref == (src if src and stamp-src*100*MS<=350*MS and stamp<1950*MS else 0))
    delay.sort()
    q = [delay[math.ceil(len(delay)*p/100)-1] if delay else None for p in (50,95,99)]
    return dict(valid=len(good),failed=19-len(good),absent=absent,late=late,empty=empty,
                wrong=wrong,critical_misses=missed,completion_ns=q,
                single_bytes=976+r["control"]+r["payload"],reconnect_6=6 in good,
                reconnect_17=17 in good if slow else None)


def score(row):
    check(row["archive_sha256"]==SHA and row["wall_ns"] >= 2000*MS)
    check(row["cpu_s"]>=0 and row["peak_bytes"]>0)
    check(len(row["source"])==20)
    for i,(made,dispatch) in enumerate(row["source"],1):
        check(made>=i*100*MS)
        if i<20:
            check(dispatch>=max(made,(i*100+8)*MS))
            for reader in ("fast","slow"):
                completed=row[reader]["decisions"][i-1][0]
                check(not completed or completed>=dispatch)
        else:
            check(not dispatch)
    pair = {name:check_reader(row["mode"],name,row[name]) for name in ("fast","slow")}
    pair["total_bytes"] = sum(r["single_bytes"] for r in pair.values())-976
    return pair


def run(exe,output):
    exe = exe.resolve(strict=True)
    order = MODES if sys.platform=="win32" else MODES[::-1]
    with output.open("x",encoding="ascii",newline="\n") as out:
        for mode in order:
            row=json.loads(subprocess.check_output([exe,mode],timeout=20))
            check(row["mode"]==mode)
            row["os"]=sys.platform
            row["archive_sha256"]=hashlib.sha256(bytes.fromhex(row.pop("archive"))).hexdigest()
            out.write(json.dumps(row,separators=(",",":"))+"\n")
            out.flush()
            print(mode,score(row)["total_bytes"],flush=True)


def verify(path):
    rows=[json.loads(line) for line in path.read_text(encoding="ascii").splitlines()]
    check(len(rows)==6 and len({r["os"] for r in rows})==1)
    check(tuple(r["mode"] for r in rows)==(MODES if rows[0]["os"]=="win32" else MODES[::-1]))
    for row in rows:
        print(json.dumps(dict(os=row["os"],mode=row["mode"],**score(row))))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--exe",type=Path)
    args=parser.parse_args()
    if args.exe:
        run(args.exe,args.output)
    verify(args.output)
