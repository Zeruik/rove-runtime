# SPDX-License-Identifier: MIT
"""Independent supplemental acceptance for Rove 4969d6d. Run from root with -I -B."""
import hashlib,json,math,os,statistics,struct,subprocess as sp,sys,tempfile,time,zlib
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
def worker():
    inp=sys.stdin.buffer
    print("ready",flush=True)
    while True:
        latest=hint=None
        for i in range(1,20):
            h=inp.read(1)
            if not h:return
            data=inp.read(h[0]*24)
            now=i*T+8000000
            incoming=None
            provisional=None
            if hint:
                check(hint[9]==i*T and now<hint[10])
                provisional=hint[11]
            off=0
            while off<len(data):
                if data[off:off+4]==b"RDN1":
                    e=unpack(R,data[off:off+72]);off+=72
                    check(e[8]<=now)
                    if e[2]==3:
                        check(e[7]==i and not hint and e[9]>now)
                        hint=e
                    elif e[2] in (4,5):
                        check(hint and hint[7]==e[7] and hint[9]==e[9])
                        hint=None
                    elif e[2]==6:
                        check(i==19 and hint is None)
                else:
                    x=unpack(V,data[off:off+48]);off+=48
                    check(x[0]==b"ROVE" and x[3]==1 and x[6]==i and i!=5)
                    incoming=x[6],x[7],x[8]
            if incoming:latest=incoming
            usable=bool(latest and now-latest[1]<=350000000)
            answer=[latest[0] if usable else None,latest[2] if usable else None,provisional]
            if i==19:latest=hint=None
            print(json.dumps(answer),flush=True)
def q(times):
    return [sorted(times)[math.ceil(len(times)*r/100)-1] for r in (50,95,99)]
def trial(exe,mode,child):
    args={"ordinary":[],"hold":[],"velocity":["--velocity"],"floor":["--velocity","--budget","144"]}[mode]
    with tempfile.TemporaryDirectory() as d:
        start=clock()
        out=sp.check_output([exe,"--save","--events",*args],cwd=d,timeout=15)
        record=(Path(d)/"room.rvr").read_bytes()
        saved=clock()-start
    check(hashlib.sha256(record).hexdigest()=="abbd2a6d188edf4625963577ebfe143bf909eb8637e196ba0e2ad3743b17cb21")
    # Same recorder process including default trace creation for ordinary, discarded before IPC.
    if mode=="ordinary":out=b""
    groups={i:[] for i in range(1,20)}
    for j in range(0,len(out),72):
        data=out[j:j+72]
        e=unpack(R,data)
        groups[max(1,e[8]//T)].append(data)
    times=[]; values=[]; costs=0
    for i in range(1,20):
        before=clock()
        bs=groups[i]
        notice=any(R.unpack(f)[2]==2 and R.unpack(f)[7]==i for f in bs)
        send=i!=5 and (mode=="ordinary" or notice)
        packet=b"".join(bs)+(record[16+48*(i-1):16+48*i] if send else b"")
        child.stdin.write(bytes([len(packet)//24])+packet);child.stdin.flush()
        result=json.loads(child.stdout.readline())
        times.append(clock()-before)
        values.append(result)
        costs+=len(packet)
    wall=clock()-start
    truth=[unpack(V,record[i:i+48])[8] for i in range(16,976,48)]
    stale=[];wrong=[];held=[];missed=[];provisional=[];valid=[]
    for i,(ref,value,guess) in enumerate(values,1):
        if guess is not None:provisional.append([i,truth[i-1]-guess])
        if ref is None:stale.append(i)
        else:
            check(value==truth[ref-1] and ref<=i and ref!=5)
            if ref!=i:held.append(i)
            if abs(value-truth[i-1])>0.25:wrong.append(i)
            else:valid.append(i)
        if i>1 and abs(truth[i-1]-truth[i-2])>=1 and ref!=i:missed.append(i)
    row=dict(mode=mode,archive=len(record),control=len(out),payload=costs-len(out),total=len(record)+costs,
             ordinary_plus_sideband=len(record)+18*48+len(out),timely_valid=len(valid),invalid_age_or_empty=stale,
             wrong=wrong,held=held,critical_misses=missed,provisional_residuals=provisional,
             valid_age_ms=[(i-values[i-1][0])*100+8 for i in valid],passed=len(valid)==19 and not missed)
    return row,times,wall,saved
def run():
    exe=Path(sys.argv[1]).resolve(strict=True)
    modes=["ordinary","hold","velocity","floor"]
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
