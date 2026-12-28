# SPDX-License-Identifier: MIT
"""PPC-3 fixed study. Execute from the source tree. Synthetic data only."""
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ppc_demand import Dashboard, Demand, POLICIES, SOURCE, STEP, encode, decode


def peak():
    if sys.platform == "win32":
        import ctypes as c
        class Info(c.Structure):
            _fields_ = [("cb",c.c_uint32), ("faults",c.c_uint32),
                        ("high",c.c_size_t), ("rest",c.c_size_t*7)]
        info = Info()
        info.cb = c.sizeof(info)
        if not c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1), c.byref(info), info.cb):
            raise OSError("process memory")
        return info.high
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            return int(line.split()[1])*1024
    raise RuntimeError("peak unavailable")


def source(seed,wave,fault):
    rng = random.Random(seed)
    for i in range(1,602):
        k = seed+i
        if wave == "smooth":
            x,y = 21+math.sin(2*math.pi*k/50),48+4*math.cos(2*math.pi*k/75)
        elif wave == "step":
            high = (k//23)%2
            x,y = 21+3*high,48-8*high
        else:
            x,y = 21+rng.uniform(-0.8,0.8),48+rng.uniform(-3,3)
        t = i*STEP
        yield dict(v=1,kind="observation",source=SOURCE,seq=i,capture=t,
                   raw=t+(10*i if fault=="drift" else 0),receive=t+3000,
                   visible=t+8000,celsius=round(x,5),rh=round(y,5))


def mae(values):
    if values:
        return [math.fsum(column)/len(values) for column in zip(*values)]


def run(seed,policy,wave,fault,folder=None):
    archive, latency, errors, hints = [], [], [], []
    granted = policy in ("predictive","adaptive")
    d = Dashboard(Demand(policy=policy,predict=granted),allow_prediction=granted)
    frozen = None
    covered = restored = 0
    previous_loss = False
    for obs in source(seed,wave,fault):
        # One-way recorder. Never expose the generator or future truth to the model.
        archive.append(encode(obs))
        if frozen is not None:
            kind,pair = frozen
            diff = None
            if pair is not None:
                diff = [abs(pair[0]-obs["celsius"]),abs(pair[1]-obs["rh"])]
                if kind == "prediction":
                    hints.append(diff)
                    covered += int(all(a<=b for a,b in zip(diff,d.d.tolerance)))
            errors.append(diff)
        i = obs["seq"]
        lost = fault=="outage" and 10 <= i%40 <= 14
        start = time.perf_counter_ns()
        d.tick(None if lost else obs,obs["capture"]+20000,final=i==601)
        if i <= 600:
            frozen = d.view(obs["capture"]+STEP)
            latency.append(time.perf_counter_ns()-start)
            if previous_loss and not lost:
                if frozen[0] != "held" or d.last["seq"] != i:
                    raise RuntimeError("no authoritative refresh")
                restored += 1
        previous_loss = lost
    if len(errors)!=600 or len(archive)!=601:
        raise RuntimeError("horizon")
    raw = b"".join(archive)
    if list(map(decode,archive)) != list(source(seed,wave,fault)):
        raise RuntimeError("archive changed")
    if folder:
        stem = folder / f"{seed}-{wave}-{fault}-{policy}"
        for suffix,content in ((".observed.jsonl",raw),(".dashboard.jsonl",b"".join(d.log))):
            with stem.with_suffix(suffix).open("xb") as out:
                out.write(content)
            if stem.with_suffix(suffix).read_bytes() != content:
                raise RuntimeError("file replay mismatch")
    events = [decode(line) for line in d.log]
    sent = sum(e["kind"]=="prediction" for e in events)
    settled = [e for e in events if e["kind"]=="correction"]
    if sent != len(hints) or len(settled) != sent:
        raise RuntimeError("unaccounted prediction")
    latency.sort()
    available = [e for e in errors if e is not None]
    return dict(seed=seed,policy=policy,wave=wave,fault=fault,measurements=len(archive),
                archive_sha256=hashlib.sha256(raw).hexdigest(),archive_bytes=len(raw),
                messages=len(events),dashboard_bytes=sum(map(len,d.log)),
                notices=sum(e.get("op")=="notice" for e in events),
                hints=len(hints),covered=covered,corrections=len(settled),
                invalidated=sum(e.get("op")=="invalidate" for e in settled),
                misses=sum(e.get("miss",False) for e in settled),reconnected=restored,
                available=len(available),held=len(available)-len(hints),unavailable=600-len(available),
                mae=mae(available),hint_mae=mae(hints),errors=errors,
                latency_ns=[latency[math.ceil(600*q/100)-1] for q in (50,95,99)])


def worker(seed,policy,folder):
    if seed not in (17,71) or policy not in POLICIES:
        raise ValueError("not preregistered")
    start = time.process_time_ns()
    rows = [run(seed,policy,w,f,folder) for w in ("smooth","step","noise")
            for f in ("clean","drift","outage")]
    cpu = time.process_time_ns()-start
    high = peak()
    for row in rows:
        row.update(process_cpu_ns=cpu,process_peak_bytes=high)
    print(json.dumps(rows,separators=(",",":")))


def study():
    system = "windows" if sys.platform=="win32" else "linux"
    if system=="linux" and "microsoft" in Path("/proc/sys/kernel/osrelease").read_text().lower():
        system="wsl"
    results = []
    for seed in (17,71):
        batches = []
        for policy in (POLICIES if seed==17 else POLICIES[::-1]):
            command = [sys.executable,"-I","-B",__file__,str(seed),policy]
            batches.append(json.loads(subprocess.check_output(command,timeout=60)))
        for group in zip(*batches):
            if len({r["archive_sha256"] for r in group}) != 1:
                raise RuntimeError("unequal acquisition")
            common = [i for i in range(600) if all(r["errors"][i] is not None for r in group)]
            for r in group:
                errors = r.pop("errors")
                r.update(os=system,common=len(common),common_mae=mae([errors[i] for i in common]))
                results.append(r)
    for row in results:
        print(json.dumps(row,separators=(",",":")))


if __name__ == "__main__":
    if len(sys.argv)==1:
        study()
    elif len(sys.argv) in (3,4):
        worker(int(sys.argv[1]),sys.argv[2],Path(sys.argv[3]) if len(sys.argv)==4 else None)
    else:
        raise SystemExit("usage: ppc_study.py [seed policy [empty-output-directory]]")
