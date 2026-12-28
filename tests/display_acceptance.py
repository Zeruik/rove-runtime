# SPDX-License-Identifier: MIT
"""Run with python -I -B tests/display_acceptance.py <trusted rove-notify>.

Finite fixture. Preflight --display separately, then time --save --events and
local replay to a persistent consumer. No continuous transport measurement.
Counts include the archive and application bytes, excluding harness framing,
IPC acknowledgements and OS overhead. Simulated ages are independent of IPC.
"""
import hashlib,json,math,struct,subprocess as sp,sys,tempfile,time,zlib
from pathlib import Path
R=struct.Struct("<4sBBBBIQQQQQddI")
V=struct.Struct("<4sBBBBIQQddI")
T=100000000
clock=time.perf_counter_ns
def check(cond):
    if not cond: raise ValueError("replay contract")
def unpack(codec,b):
    x=codec.unpack(b)
    check(x[-1]==zlib.crc32(b[:-4]))
    return x
def allowed(mode,closed,notice):
    # Trusted local subscription setup. A control frame cannot grant fallback.
    return mode=="ordinary" or (mode=="fallback" if closed else notice)


def worker():
    inp=sys.stdin.buffer
    print("ready",flush=True)
    while True:
        policy=inp.readline()
        if not policy:return
        mode=policy.decode("ascii").strip()
        check(mode in ARGS)
        closed=False
        latest=hint=None
        for i in range(1,20):
            h=inp.read(1)
            if not h:return
            data=inp.read(h[0]*24)
            now=i*T+8000000
            notice=False
            incoming=None
            provisional=None
            if hint:
                check(hint[9]==i*T and now<hint[10])
                provisional=hint[11]
            off=0
            while off<len(data):
                if data[off:off+4]==b"RDN1":
                    e=unpack(R,data[off:off+72]);off+=72
                    check(not closed and e[8]<=now)
                    if e[2]==2:
                        check(e[7]==i)
                        notice=True
                    if e[2]==3:
                        check(e[7]==i and not hint and e[9]>now)
                        hint=e
                    elif e[2] in (4,5):
                        check(hint and hint[7]==e[7] and hint[9]==e[9])
                        hint=None
                    elif e[2]==6:
                        check(i in (1,19) and hint is None)
                        closed=True
                        if i==1:latest=None
                else:
                    x=unpack(V,data[off:off+48]);off+=48
                    check(x[0]==b"ROVE" and x[3]==1 and x[6]==i and i!=5)
                    check(allowed(mode,closed,notice) and incoming is None)
                    incoming=x[6],x[7],x[8]
            if incoming:latest=incoming
            usable=bool(latest and now-latest[1]<=350000000)
            answer=[latest[0] if usable else None,latest[2] if usable else None,provisional]
            if i==19:latest=hint=None
            print(json.dumps(answer),flush=True)
def q(times):
    return [sorted(times)[math.ceil(len(times)*r/100)-1] for r in (50,95,99)]
VISIBLE=tuple(i for i in range(1,20) if i!=5)
NOTICE=(1,3,6,8,12,16)
ARGS={"ordinary":[],"hold":[],"velocity":["--velocity"],
      "floor":["--velocity","--budget","144"],
      "fallback":["--velocity","--budget","144","--fallback"]}
# (RDN1, RVF1, total with archive) bytes, independently fixed for this trace.
EXPECTED={"ordinary":(0,864,1840),"hold":(576,288,1840),"velocity":(864,288,2128),
          "floor":(144,0,1120),"fallback":(144,864,1984)}


def observation(i):
    value=20+i/8 if i<=7 else 23.
    data=V.pack(b"ROVE",1,0,1,0,48,i,i*T,value,0.04,0)[:-4]
    return data+struct.pack("<I",zlib.crc32(data))


def transcript(mode):
    limited=mode in ("floor","fallback")
    velocity=limited or mode=="velocity"

    def event(kind,ref,ms,target=0,expiry=0,value=0.,width=0.,flag=0):
        data=R.pack(b"RDN1",0,kind,flag,0,0,1,ref,ms*1000000,target*1000000,
                    expiry*1000000,value,width,0)[:-4]
        return data+struct.pack("<I",zlib.crc32(data))

    intent=event(1,144 if limited else 936,0,350,2100,0.25,0.25 if velocity else 0,int(velocity))
    if limited:
        return intent+event(6,0,108)
    n1,n3,n6,n8,n12,n16=[event(2,i,i*100+8,i*100) for i in NOTICE]
    first=event(3,2,208,300,345,20.375,0.25)+event(4,2,308,300) if velocity else b""
    step=event(3,7,708,800,845,21.,0.25)+event(4,7,808,800,value=2.) if velocity else b""
    return intent+n1+first+n3+n6+step+n8+n12+n16+event(6,0,1908)


def display(exe,mode,d):
    # Also preflight the default CLI for ordinary to equalize process launches.
    # Discard its sparse copies. Ordinary uses only the saved archive.
    ids=VISIBLE if mode=="fallback" else () if mode=="floor" else NOTICE
    stream=sp.check_output([exe,"--display",*ARGS[mode]],cwd=d,timeout=15)
    check(stream==b"".join(observation(i) for i in ids))
    if mode=="ordinary":
        return {}
    return {i:stream[j*48:(j+1)*48] for j,i in enumerate(ids)}


def trial(exe,mode,child):
    args=ARGS[mode]
    expected=transcript(mode)
    with tempfile.TemporaryDirectory() as d:
        copies=display(exe,mode,d)
        # Per-session local authorization outside the timed application data.
        child.stdin.write(mode.encode("ascii")+b"\n")
        child.stdin.flush()
        start=clock()
        out=sp.check_output([exe,"--save","--events",*args],cwd=d,timeout=15)
        record=(Path(d)/"room.rvr").read_bytes()
        saved=clock()-start
    check(hashlib.sha256(record).hexdigest()=="abbd2a6d188edf4625963577ebfe143bf909eb8637e196ba0e2ad3743b17cb21")
    check(out==expected and len(record)==976)
    # Same recorder process including default trace creation for ordinary, discarded before IPC.
    if mode=="ordinary":
        out=b""
        copies={i:record[16+48*(i-1):16+48*i] for i in VISIBLE}
    groups={i:[] for i in range(1,20)}
    for j in range(0,len(out),72):
        data=out[j:j+72]
        e=unpack(R,data)
        groups[max(1,e[8]//T)].append(data)
    times=[]; values=[]; costs=0
    for i in range(1,20):
        before=clock()
        packet=b"".join(groups[i])+copies.get(i,b"")
        child.stdin.write(bytes([len(packet)//24])+packet);child.stdin.flush()
        result=json.loads(child.stdout.readline())
        times.append(clock()-before)
        values.append(result)
        costs+=len(packet)
    wall=clock()-start
    truth=[unpack(V,record[i:i+48])[8] for i in range(16,976,48)]
    stale=[];wrong=[];held=[];missed=[];provisional=[];valid=[]
    last=None
    for i,(ref,value,guess) in enumerate(values,1):
        if i in copies:last=i
        age_ms=(i-last)*100+8 if last else None
        check(ref==(last if last and age_ms<=350 else None))
        check((value is None)==(ref is None))
        if guess is not None:provisional.append([i,truth[i-1]-guess])
        if ref is None:stale.append(i)
        else:
            check(1<=ref<=i and ref!=5 and value==truth[ref-1] and (i-ref)*100+8<=350)
            if ref!=i:held.append(i)
            if abs(value-truth[i-1])>0.25:wrong.append(i)
            else:valid.append(i)
        if i>1 and abs(truth[i-1]-truth[i-2])>=1 and ref!=i:missed.append(i)
    row=dict(mode=mode,archive=len(record),control=len(out),payload=costs-len(out),total=len(record)+costs,
             ordinary_plus_sideband=len(record)+18*48+len(out),timely_valid=len(valid),invalid_age_or_empty=stale,
             wrong=wrong,held=held,critical_misses=missed,provisional_residuals=provisional,
             valid_age_ms=[(i-values[i-1][0])*100+8 for i in valid],passed=len(valid)==19 and not missed)
    check((row["control"],row["payload"],row["total"])==EXPECTED[mode])
    check(provisional==([[3,0.],[8,2.]] if mode=="velocity" else []))
    if mode=="floor":
        check(not valid and stale==list(range(1,20)) and missed==[8] and not row["passed"])
    else:
        check(row["passed"] and not wrong and not stale)
    row.update(explicit_fallback=mode=="fallback",required=19,
               timing="finite save+events and local replay; display preflight excluded",
               savings_bytes=EXPECTED["ordinary"][2]-row["total"] if row["passed"] else None)
    return row,times,wall,saved
def run():
    exe=Path(sys.argv[1]).resolve(strict=True)
    modes=list(ARGS)
    check(not allowed("floor",True,True) and not allowed("hold",True,True))
    check(allowed("fallback",True,False) and not allowed("velocity",False,False))
    with tempfile.TemporaryDirectory() as d:
        for option in ("--record","--events"):
            for pair in (("--display",option),(option,"--display")):
                bad=sp.run([exe,*pair],cwd=d,capture_output=True,timeout=15)
                check(bad.returncode==2 and not bad.stdout)
    rows={};times={m:[] for m in modes};walls={m:[] for m in modes};saves={m:[] for m in modes}
    with sp.Popen([sys.executable,"-I","-B",__file__,"worker"],stdin=sp.PIPE,stdout=sp.PIPE) as child:
        check(child.stdout.readline().strip()==b"ready")
        for k in range(4):
            for m in modes[k:]+modes[:k]:
                row,t,w,s=trial(exe,m,child)
                check(rows.setdefault(m,row)==row)
                times[m]+=t;walls[m].append(w);saves[m].append(s)
        child.stdin.close();check(child.wait(timeout=10)==0)
    for m in modes:
        print(json.dumps(dict(**rows[m],os=sys.platform,ipc_roundtrip_ns=q(times[m]),cold_total_ns=walls[m],
                              launch_save_ns=saves[m],per_decision_ns=times[m]),separators=(",",":")))
if __name__=="__main__":
    worker() if sys.argv[1]=="worker" else run()
