# SPDX-License-Identifier: MIT
"""Retained isolated local owner-death tests. No network or ROS."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from observation_package import unpack, compile_example
ZIP="a4b39f767a0b2b1243bb7770f445c675ea09f6c48dc1a4b4d6aa0e2891142367"
PIN="820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
KIT=ROOT/"build"/"roc1"/(sys.platform+"-"+uuid4().hex)
CMD=[sys.executable,"-I","-B","-S","examples/room_owner.py"]


def call(*args,fail=False):
    command=CMD+list(args)
    if args[0] in ("inspect","recover"):
        command.append("--trace")
    try:
        p=subprocess.run(command,input=b"",capture_output=True,cwd=KIT,timeout=24)
    except subprocess.TimeoutExpired as exc:
        phases=[line for line in (exc.stderr or b"").splitlines() if line.startswith(b"ROC1_PHASE ")]
        print("ROC1 timeout",args[0],phases[-20:],flush=True)
        raise
    if p.returncode!=(2 if fail else 0):
        raise RuntimeError((args[0],p.returncode,p.stderr.decode(errors="replace")[-400:]))
    return {} if fail else json.loads(p.stdout)


def snap(path):
    return {p.name:p.read_bytes() for p in path.iterdir()}


def trial(cut,mode):
    info=call("simulate","--cut",cut,*(["--receipts"] if mode else []))
    sid=info.pop("session")
    path=KIT/"build/owner-recovery"/sid
    initial=snap(path)
    assert sha256(initial["prior.rn1"]).hexdigest()==PIN
    assert info["liveStored"]==sum(map(len,initial.values()))
    before=call("inspect",sid)
    assert before["recoveredRows"]==0 and snap(path)==initial
    first=call("recover",sid)
    once=snap(path)
    assert first==call("recover",sid)==call("inspect",sid)
    assert snap(path)==once and all(once[name]==value for name,value in initial.items())
    # A replayed producer grant for this session must fail before touching the callback.
    call("_owner",sid,"normal","1",fail=True)
    assert snap(path)==once
    state={"normal":"committed","torn":"truncated","intent":"prefix","callback":"prefix",
           "receipt":"prefix","sealed":"uncommitted","renamed":"renamed_unknown","committed":"committed"}[cut]
    early=cut in ("torn","intent","callback","receipt")
    clocks=info["hostNs"]
    if early:
        assert clocks["exit"]<1000000000<=clocks["nextGroup"]<clocks["sourceEnd"]
    else:
        assert clocks["sourceEnd"]<=clocks["exit"]
    assert first["ownerState"]==state and first["callbacksInvoked"]==0 and not first["retry"]
    count=2 if cut=="torn" else 3 if early else 9
    assert first["fullRows"]==count and first["missingFromLive"]==list(range(count+1,10))
    assert first["recoveredRows"]==(0 if state=="committed" else 9)
    current=once["live.rn1" if state=="committed" else "recovered.rn1"]
    assert current==initial["prior.rn1"]
    # Probe is test-only. Read it independently of recovery and receipts.
    invoked=[int(line.split()[0]) for line in initial["probe"].splitlines()]
    prefix=[1,2] if cut in ("torn","intent") else [1,2,3] if early else [1,2,3,4,5,7,8,9]
    assert invoked==prefix and len(set(invoked))==len(invoked)
    ack=([1,2] if cut=="callback" else prefix) if mode else []
    assert first["confirmed"]==ack and first["unknown"]==[n for n in range(1,10) if n not in ack]
    assert first["sourceExpired"]==[6] and first["sourceRows"]==first["priorRows"]==9
    assert len(once)<=24 and sum(map(len,once.values()))<4096
    report=dict(platform=sys.platform,**info,ownerState=state,fullRows=count,confirmed=ack,
                unknown=first["unknown"],probe=invoked,recoveredRows=first["recoveredRows"],
                historySha=sha256(current).hexdigest(),repeatedCallbacks=0,
                finalStored=sum(map(len,once.values())))
    print("ROC1 "+json.dumps(report,separators=(",",":")),flush=True)
    return path


def negative(path,other):
    # Make sacrificial copies. Never edit a successful run.
    clean=snap(path)
    assert "3.ack" in clean
    for label in ("wrong_session","missing_source","source_truncated","stale_ack",
                  "damaged_live","damaged_recovery","missing_ack","missing_probe"):
        new=uuid4().hex
        target=path.parent/new
        target.mkdir()
        for name,data in clean.items():
            data=data.replace(path.name.encode(),new.encode())
            if name=="source.rgd":
                if label=="missing_source":
                    continue
                if label=="wrong_session":
                    data=(other/name).read_bytes()
                if label=="source_truncated":
                    data=data[:-1]
            if name=="3.ack":
                if label=="missing_ack":
                    continue
                if label=="stale_ack":
                    data=data.replace(b" 1 3 ",b" 2 3 ")
            if name=="live.part" and label=="damaged_live":
                data=data[:-2]+b"0\n"
                if data==clean[name]:
                    data=data[:-2]+b"9\n"
            if name=="recovered.rn1" and label=="damaged_recovery":
                data=data[:-1]
            if name=="probe" and label=="missing_probe":
                continue
            (target/name).write_bytes(data)
        pre=snap(target)
        if label in ("missing_ack","missing_probe"):
            result=call("inspect",new)
            assert result["confirmed"]==([1,2] if label=="missing_ack" else [1,2,3])
        else:
            call("recover",new,fail=True)
        assert snap(target)==pre and pre["prior.rn1"]==clean["prior.rn1"]
    assert snap(path)==clean


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    package=ROOT/"build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip"
    print("Retained", KIT.relative_to(ROOT),flush=True)
    KIT.parent.mkdir(parents=True,exist_ok=True)
    unpack(package,ZIP,KIT)
    for name in ("room_owner.py","room_paced.cpp"):
        shutil.copyfile(ROOT/"examples"/name,KIT/"examples"/name)
    for name,src in (("room","room_observe"),("paced","room_paced")):
        compile_example(KIT,name,src)
    runs={}
    for cut in ("normal","torn","intent","callback","receipt","sealed","renamed","committed"):
        for receipt in ([False,True] if cut in ("normal","callback") else [True]):
            runs[cut,receipt]=trial(cut,receipt)
    negative(runs["receipt",True],runs["normal",True])
    with ZipFile(package) as z:
        assert all((KIT/n).read_bytes()==z.read(n) for n in z.namelist())
    print("ROC1 PASS 10 runs, 8 copies, original kit and recordings retained",flush=True)
