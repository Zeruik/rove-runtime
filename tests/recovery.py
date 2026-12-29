# SPDX-License-Identifier: MIT
"""N6. Run once to a new path or audit saved results without running a binary."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import zlib

MS=1_000_000
SHA="abbd2a6d188edf4625963577ebfe143bf909eb8637e196ba0e2ad3743b17cb21"
ORDERS={"win32":"ABCBCACAB","linux":"BACACBCBA"}


def check(ok):
    if not ok:
        raise ValueError("inconsistent recovery evidence")


def frame(i):
    data=struct.pack("<4sBBBBIQQdd",b"ROVE",1,0,1,0,48,i,i*100*MS,
                     20+i/8 if i<=7 else 23,.04)
    return (data+struct.pack("<I",zlib.crc32(data))).hex()


def audit_reader(row,name):
    r=row[name]
    slow=name=="slow"
    p=row["policy"]
    check(r["history_slots"]=={"A":0,"B":3,"C":2,"D":2}[p])
    check(r["object"]>0 and len(r["reads"])==19)
    absent={5,13,14,15,16} if slow else {5}
    sent=[i for i in range(1,20) if i not in absent]
    check(r["payload"]==len(sent)*48)
    qualify=[]
    strict=[]
    latency=[]
    missing=[]
    delayed=[]
    cleared=[]
    last=peak=notices=copies=0
    last_return=0
    recovery=None
    for i,(at,ret,ref,value,note,history) in enumerate(r["reads"],1):
        if not at:
            check(not (ret or ref or value or note or history))
            missing.append(i)
            continue
        t=i*100*MS
        check(last_return<=at<=ret<=row["wall_ns"] and at<1950*MS)
        check(at>=row["source"][i-1][2 if slow else 1])
        last_return=ret
        latency.append(ret-t)
        if ret>t+20*MS:
            delayed.append(i)
        available=[s for s in sent if s<=i]
        latest=available[-1] if available else 0
        check(ref==(latest if latest and at-latest*100*MS<=350*MS else 0))
        if ref:
            check(value==(20+ref/8 if ref<=7 else 23))
            check(ret<1950*MS and ret-ref*100*MS<=350*MS)
            check(abs(value-(20+i/8 if i<=7 else 23))<=.25)
            if at<=t+20*MS and (i!=8 or ref==8):
                qualify.append(i)
                if ret<=t+20*MS:
                    strict.append(i)
        else:
            check(value==0)
            cleared.append(i)
        window=range(last+1,i+1)
        gaps=[k for k in window if k in absent]
        skipped=list(range(last+1,i))
        old=[k for k in window if k in sent][:-1]
        jump=8 in window
        retained=old[-3:] if p=="B" else [7,8] if p=="C" and jump else []
        lost=max(0,len(old)-3) if p=="B" else 0
        flags=(int(bool(skipped))+2*bool(gaps)+4*(not ref)+8*(at>t+20*MS)+
               16*jump+32*bool(lost)+64*any(k in window and k-1 in absent for k in sent)+
               128*bool(not ref and latest))
        expected=[1,2 if slow else 1,1,i,flags,skipped[0] if skipped else 0,
                  skipped[-1] if skipped else 0,gaps[0] if gaps else 0,
                  gaps[-1] if gaps else 0,len(gaps),int(jump),lost,0]
        check(note==(expected if flags and p!="A" else []))
        check(history==[frame(k) for k in retained])
        notices+=bool(note)
        copies+=len(history)
        peak=max(peak,len(history),2 if p=="D" and jump else 0)
        if slow and i>6 and recovery is None and r["resume"]:
            check(at>=r["resume"])
            recovery=dict(tick=i,ref=ref,elapsed=ret-r["resume"],skipped=skipped,
                          explained=bool(note and note[4]&1),retained=retained,
                          unavailable=[k for k in skipped if k not in retained],
                          proof=retained==[7,8],step_lag=ret-800*MS if retained==[7,8] else None)
        last=i
    check(peak==r["peak_history"])
    if slow:
        six=r["reads"][5][1]
        injected=bool(six and six<1160*MS<=r["resume"])
    else:
        check(not r["resume"])
        injected=False
    recovered=bool(injected and recovery and recovery["tick"]==recovery["ref"]==11
                   and recovery["elapsed"]<=20*MS and recovery["skipped"]==[7,8,9,10]
                   and recovery["explained"] and recovery["proof"] and 16 in cleared
                   and 17 in strict and r["reads"][16][2]==17)
    return dict(locked=len(qualify),valid=len(strict),critical=8 in strict,missing=missing,
                late=delayed,cleared=cleared,latency=latency,receipts=notices,copies=copies,
                extra=notices*row["receipt_size"]+copies*48,recovery=recovery,
                recovered=recovered,restored=17 in strict and r["reads"][16][2]==17,
                injected=injected)


def score(row):
    check(row["archive_sha256"]==SHA and row["receipt_size"]==104)
    check(row["timer"]=={"linux":"clock-monotonic","win32":"waitable-high"}[row["os"]])
    check(row["peak_bytes"]>0 and row["cpu_s"]>=0 and row["wall_ns"]>=2000*MS)
    check(len(row["source"])==20 and row["closed"]>=1950*MS)
    previous=0
    for i,(made,first,second) in enumerate(row["source"],1):
        check(made>=max(previous,i*100*MS))
        if i<20:
            check(second>=first>=max(made,(i*100+8)*MS))
            previous=second
        else:
            check(previous<=row["closed"]<=made and not first and not second)
    a,b=(audit_reader(row,k) for k in ("fast","slow"))
    return dict(fast=a,slow=b,total=2512+a["extra"]+b["extra"])


def run(exe,out):
    exe=exe.resolve(strict=True)
    with out.open("x",encoding="ascii",newline="\n") as f:
        for mode in ORDERS[sys.platform]:
            data=subprocess.check_output([exe,mode],timeout=20)
            row=json.loads(data)
            check(row["policy"]==mode)
            row["os"]=sys.platform
            row["archive_sha256"]=hashlib.sha256(bytes.fromhex(row.pop("archive"))).hexdigest()
            f.write(json.dumps(row,separators=(",",":"))+"\n")
            f.flush()


def percentiles(values):
    values=sorted(values)
    return [values[math.ceil(len(values)*q/100)-1] for q in (50,95,99)] if values else []


def report(path):
    rows=[json.loads(line) for line in path.read_text(encoding="ascii").splitlines()]
    check(len(rows)==9 and len({r["os"] for r in rows})==1)
    check("".join(r["policy"] for r in rows)==ORDERS[rows[0]["os"]])
    return [(r,score(r)) for r in rows]


def explain(row,result):
    slow=result["slow"]
    print(row["os"],row["policy"],"fast",str(result["fast"]["valid"])+"/19",
          "slow",str(slow["valid"])+"/19","charged",result["total"],"B")
    d=slow["recovery"]
    if d:
        print("  After pause / 恢复后", "current",d["ref"] or "unavailable",
              "missed ticks",d["skipped"] if d["explained"] else "no receipt",
              "history",d["retained"],"not retained",d["unavailable"] if d["explained"] else "unknown")
        if d["proof"]:
            print("  History only / 仅历史证据   #7 20.875 C -> #8 23 C",
                  "delay",round(d["step_lag"]/MS,3),"ms")
        print("  Deadline misses / 超时",slow["late"],"absent / 未回调",slow["missing"])
    print("  Step on time / 突变准时",slow["critical"],"cleared",slow["cleared"],
          "reconnected #17",slow["restored"],"recovery gate",slow["recovered"])


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path",type=Path)
    parser.add_argument("--exe",type=Path)
    args=parser.parse_args()
    if args.exe:
        run(args.exe,args.path)
    for row,result in report(args.path):
        explain(row,result)
