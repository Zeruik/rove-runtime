# SPDX-License-Identifier: MIT
"""Batch reconstruction from RFC 003. No dependency on the streaming implementation."""
from collections import defaultdict
import hashlib
import itertools
import json
import math
from pathlib import Path
import random
import statistics
import sys

BASE = ("smooth","step","noise")
WAVES = BASE+("mismatch",)
LINKS = ("clean","outage","drift")
MODES = ("hold","velocity","robust","selective")


def pack(*values):
    return (json.dumps(values,separators=(",",":"),allow_nan=False)+"\n").encode()


def series(seed,wave):
    r = random.Random(seed)
    y = [None]
    for i in range(1,402):
        k = i+seed
        z = r.uniform(-1,1)
        base = 21+math.sin(k*2*math.pi/80)
        value = {"smooth":base+0.005*z, "step":24 if k//31%2 else 21, "noise":21+0.8*z,
                 "mismatch":base if i<=200 else 21+math.sin(k*2*math.pi/9)+0.15*z}[wave]
        y.append(round(value,6))
    return y


def differences(y,i,n):
    return [y[j]-y[j-1] for j in range(i,i-n,-1)]


def eligible(y,i):
    d = differences(y,i,4)
    return (abs(d[0])>=0.01 and all(abs(v)<=0.15 for v in d)
            and all(abs(d[j]-d[j+1])<=0.04 for j in range(3)))


def residuals(seeds,c):
    for s,w in itertools.product(seeds,BASE):
        y=series(s,w)
        for i in range(5,401):
            if eligible(y,i):
                yield abs(y[i+1]-(y[i]+c*(y[i]-y[i-1])))


def scores(seed,wave,link,mode,c,width):
    y=series(seed,wave)
    archive=b"".join(pack(i,100000*i,(100010 if link=="drift" else 100000)*i,
                          100000*i+3000,100000*i+8000,y[i]) for i in range(1,402))
    hidden={i for i in range(1,402) if link=="outage" and 20<=i%50<=24}
    errors, hints = [], []
    extra = sent = misses = invalid = 0
    resume = 1
    for i in range(1,401):
        t=i*100000
        if i in hidden:
            latest=i-i%50+19
            if i+1-latest<=3:
                errors.append(abs(y[i+1]-y[latest]))
            continue
        sent+=len(pack(i,t,y[i]))
        guess=None
        n={"hold":0,"velocity":2,"robust":4,"selective":5}[mode]
        if n and link!="drift" and i>=n and not hidden.intersection(range(i-n+1,i+1)):
            if n==2:
                guess=y[i]+(y[i]-y[i-1])
            if n==4:
                guess=y[i]+sorted(differences(y,i,3))[1]
            if n==5 and i>=resume and eligible(y,i) and c and width<=0.25:
                guess=y[i]+c*(y[i]-y[i-1])
        if guess is None:
            errors.append(abs(y[i+1]-y[i]))
            continue
        extra+=len(pack(i,t+20000,t+100000,t+145000,guess,width if n==5 else None))
        err=y[i+1]-guess
        errors.append(abs(err))
        hints.append(abs(err))
        if i+1 in hidden:
            extra+=len(pack(i,None,None))
            invalid+=1
        else:
            extra+=len(pack(i,i+1,err))
            if n==5 and abs(err)>width:
                misses+=1
                resume=i+6
    return dict(measurements=401,archive_sha256=hashlib.sha256(archive).hexdigest(),
                archive_bytes=len(archive),available=len(errors),held=len(errors)-len(hints),
                unavailable=400-len(errors),hints=len(hints),misses=misses,invalidated=invalid,
                covered=sum(e<=width for e in hints) if mode=="selective" else None,
                dashboard_bytes=sent,extra_bytes=extra,reconnects=8 if hidden else 0,
                mae=statistics.fmean(errors),max_error=max(errors),
                hint_mae=statistics.fmean(hints) if hints else None)


def verify(path):
    train={c:list(residuals((101,103,107),c)) for c in (0,0.5,1)}
    coef=min(train,key=lambda c:statistics.fmean(train[c]))
    cal=sorted(residuals((211,223,227),coef))
    if len(cal)<100:
        raise ValueError("insufficient calibration")
    width=cal[math.ceil(0.95*(len(cal)+1))-1]
    missing=set(itertools.product(("windows","wsl"),(307,311,313),WAVES,LINKS,MODES))
    rows={}
    for line in path.read_bytes().splitlines():
        r=json.loads(line)
        key=tuple(r[k] for k in ("os","seed","wave","link","policy"))
        missing.remove(key)
        rows[key]=r
        expected=scores(*key[1:],coef,width)
        expected.update(train_n=len(train[coef]),cal_n=len(cal),coefficient=coef,width=width)
        for k,v in expected.items():
            if r[k]!=v:
                raise ValueError((key,k,v,r[k]))
    if missing:
        raise ValueError("missing cells")
    for system in ("windows","wsl"):
        failures=defaultdict(int)
        coverage=defaultdict(lambda:[0,0])
        for (os,seed,w,l,p),r in rows.items():
            if os!=system or p!="selective":
                continue
            hold=rows[os,seed,w,l,"hold"]["mae"]
            if (w,l)==("smooth","clean"):
                failures["smooth"]+=r["mae"]>0.9*hold
            else:
                failures["other"]+=r["mae"]>hold+1e-9
            failures["bytes"]+=r["extra_bytes"]>r["dashboard_bytes"]
            coverage[w,l][0]+=r["covered"]
            coverage[w,l][1]+=r["hints"]
        failures["coverage"]=sum(a<0.9*b for a,b in coverage.values())
        print(system,"verified 144 cells, gate failures",dict(failures))


if __name__=="__main__":
    verify(Path(sys.argv[1]))
