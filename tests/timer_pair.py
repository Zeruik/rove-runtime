# SPDX-License-Identifier: MIT
"""Preregistered N5. Run once to a new JSONL, or rescore an existing file."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import statistics
import subprocess
import sys

base = runpy.run_path(str(Path(__file__).with_name("continuous.py")))
MS = base["MS"]
check = base["check"]


def order(system):
    check(system in ("win32","linux"))
    return ("ABBA" if system=="win32" else "BAAB")*6


def validate(row, system, n):
    check(row["os"]==system and row["pair"]==n//2+1 and row["arm"]==order(system)[n])
    check(row["mode"]=="ordinary" and 1950*MS<=row["closing"]<=row["wall_ns"])
    backend = "waitable-high" if system=="win32" else "clock-monotonic"
    check(row["backend"] in (("standard",) if row["arm"]=="A" else (backend,"fallback")))
    result=base["score"](row)
    check(result["total_bytes"]==2512 and len(row["schedule"])==20)
    check(not row["fast"]["resume"])
    for key in ("fast","slow"):
        check(len(row[key]["returned"])==19)
    prev=0
    for i,((planned,due,second),(made,dispatch)) in enumerate(zip(row["schedule"],row["source"]),1):
        check(planned==100*i*MS and prev<=made)
        if i==20:
            check(due==second==0 and row["closing"]<=made)
            continue
        check(due==planned+8*MS and second>=dispatch)
        prev=second
        for key,begin in (("fast",dispatch),("slow",second)):
            at=row[key]["decisions"][i-1][0]
            ret=row[key]["returned"][i-1]
            check((not at and not ret) or begin<=at<=ret<=row["wall_ns"] and at>0)
    wake=row["slow"]["resume"]
    six=row["slow"]["returned"][5]
    check((not six and not wake) or (six and max(six,1160*MS)<=wake<=row["wall_ns"]))
    return result


def run(exe,output):
    exe=exe.resolve(strict=True)
    with output.open("x",encoding="ascii",newline="\n") as file:
        for n,arm in enumerate(order(sys.platform)):
            command="ordinary" if arm=="A" else "producer-native"
            raw=subprocess.check_output([exe,command],timeout=20)
            row=json.loads(raw)
            row.update(os=sys.platform,pair=n//2+1,arm=arm,
                       archive_sha256=hashlib.sha256(bytes.fromhex(row.pop("archive"))).hexdigest())
            file.write(json.dumps(row,separators=(",",":"))+"\n")
            file.flush()
            validate(row,sys.platform,n)
            if n%2:
                print("completed pair",n//2+1,flush=True)


def pct(values):
    from math import ceil
    values=sorted(values)
    return [values[ceil(len(values)*p/100)-1] for p in (50,95,99)] if values else [None]*3


def times(row,key):
    slow=key=="slow"
    out={k:[] for k in ("generation","dispatch","read","return","handoff")}
    good=[]
    r=row[key]
    for j,((at,ref,value),ret) in enumerate(zip(r["decisions"],r["returned"])):
        planned,due,second=row["schedule"][j]
        made,start=row["source"][j]
        out["generation"].append(made-planned)
        out["dispatch"].append((second if slow else start)-due)
        if not at:
            continue
        out["read"].append(at-planned)
        out["return"].append(ret-planned)
        out["handoff"].append(at-(second if slow else start))
        if ref and ret<1950*MS and ret-ref*100*MS<=350*MS and abs(value-(20+(j+1)/8 if j<7 else 23))<=.25:
            good.append((j+1,ret,ret<=planned+20*MS and (j!=7 or ref==8)))
    out["generation"].append(row["source"][-1][0]-row["schedule"][-1][0])
    return out,good


def summarize(rows):
    data=[base["score"](r) for r in rows]
    result=dict(bytes_per_trial=2512,backend_fallback=sum(r["backend"]=="fallback" for r in rows),
                cpu_ms=sum(r["cpu_s"] for r in rows)*1000,
                peak_bytes=max(r["peak_bytes"] for r in rows),
                wall_ns=sum(r["wall_ns"] for r in rows))
    for key in ("fast","slow"):
        records=[p[key] for p in data]
        outputs=[times(r,key) for r in rows]
        result[key]=dict(valid=sum(d["valid"] for d in records),
            strict=sum(ok for _,good in outputs for _,_,ok in good),
            expired_returns=sum(ref!=0 and (ret>=1950*MS or ret-ref*100*MS>350*MS)
                for r in rows for (_,ref,_),ret in zip(r[key]["decisions"],r[key]["returned"])),
            complete=sum(d["valid"]==19 for d in records),
            **{k:sum(len(d[k]) for d in records) for k in ("absent","late","empty","wrong","critical_misses")},
            ns={name:pct(v for out,_ in outputs for v in out[name]) for name in outputs[0][0]})
    recovery=[]
    for row in rows:
        r=row["slow"]
        wake=r["resume"]
        _,good=times(row,"slow")
        fresh=next((t-wake for i,t,_ in good if wake and i>6 and t>=wake),None)
        timely=next((t-wake for i,t,ok in good if wake and i>=12 and ok and t>=wake),None)
        recovery.append([wake-1160*MS if wake else None,fresh,timely,
                         r["decisions"][15][0]>0 and r["decisions"][15][1]==0,
                         r["decisions"][16][1]==17 and any(i==17 and ok for i,t,ok in good)])
    result["recovery"]=dict(probes=recovery,
        injection_failures=sum(not (0<row["slow"]["returned"][5]<1160*MS
                                   <=row["slow"]["resume"]) for row in rows),
        ns=[pct(p[i] for p in recovery if p[i] is not None) for i in range(3)],
        missing=[sum(p[i] is None for p in recovery) for i in range(3)],
        expired=sum(p[3] for p in recovery),reconnected=sum(p[4] for p in recovery))
    return result


def interval(d):
    check(len(d)==12)
    return dict(differences=d,median=statistics.median(d),bounds=[sorted(d)[2],sorted(d)[9]])


def report(path):
    rows=[json.loads(line) for line in path.read_text(encoding="ascii").splitlines()]
    check(len(rows)==24)
    system=rows[0]["os"]
    for n,row in enumerate(rows):
        validate(row,system,n)
    a,b=([r for r in rows if r["arm"]==arm] for arm in "AB")
    diff=[base["score"](y)["fast"]["valid"]-base["score"](x)["fast"]["valid"] for x,y in zip(a,b)]
    def tail(r):
        return pct(times(r,"fast")[0]["read"])[1]
    tails=[(tail(x),tail(y)) for x,y in zip(a,b)]
    p95=None if any(None in t for t in tails) else interval([y-x for x,y in tails])
    out=dict(os=system,A=summarize(a),B=summarize(b),slots=interval(diff),p95_ns=p95)
    for first in "AB":
        out[first+("B" if first=="A" else "A")]=statistics.median(
            d for j,d in enumerate(diff) if rows[2*j]["arm"]==first)
    out["improved"]=(out["slots"]["bounds"][0]>0 and
        out["B"]["fast"]["critical_misses"]<=out["A"]["fast"]["critical_misses"] and
        all(not out[k]["backend_fallback"] and not out[k]["recovery"]["injection_failures"]
            and not out[k]["fast"]["expired_returns"] and not out[k]["slow"]["expired_returns"]
            and not out[k]["fast"]["wrong"] and not out[k]["slow"]["wrong"] for k in "AB"))
    return out


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    parser.add_argument("--exe",type=Path)
    args=parser.parse_args()
    if args.exe:
        run(args.exe,args.path)
    print(json.dumps(report(args.path),separators=(",",":")))
