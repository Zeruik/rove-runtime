# SPDX-License-Identifier: MIT
"""Check scoped synthetic interruption cases in a disposable Preview 2 extraction."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from room_restart import PY, ZIP, PIN, unpack, compile_example, EXT, call, build


def test(root,case,evidence):
    command=PY+["examples/room_cuts.py","--case",case]
    data=call(root,command+(["--evidence"] if evidence else []))
    r=json.loads(data)
    assert r["case"]==case and r["evidence"] is evidence and r["retry"] is False
    writer=case.startswith(("writer","both"))
    subscriber=case.startswith(("subscriber","both"))
    states=["committed"]*9
    acks=["ack"]*9
    callbacks=["confirmed" if evidence else "entered_unknown"]*9
    callbacks[5]="expired"
    if writer:
        states[3:5]=acks[3:5]=["gap","gap"]
        if case.endswith("before"):
            states[2]="uncommitted"
        if case.endswith("torn"):
            states[2]="truncated"
        if not case.endswith("after"):
            acks[2]="unknown"
    if subscriber:
        callbacks[2:5]=["entered_unknown","gap","gap"]
    assert r["states"]==states and r["writeAck"]==acks and r["subscription"]==callbacks
    assert r["priorRows"]==r["sourceRows"]==9 and r["currentRows"]==(None if writer else 9)
    assert r["pipe"]["source"]==491 and r["stored"]<=2048
    t=r["hostNs"]
    assert 1000000000<=t["nextGroup"]<t["sourceClosed"] and t["sourceClosed"]>=2500000000
    for key,failed in [("writerExit",writer),("subscriberExit",subscriber)]:
        assert (key in t)==failed
        if failed:
            assert 500000000<=t[key]<1000000000 and t["nextGroup"]<t["ready"]<1500000000
    if case=="both-before":
        assert t["subscriberExit"] < t["writerExit"]
    if case=="both-after":
        assert t["writerExit"] < t["subscriberExit"]
    assert not list((root/"build/room-cuts").iterdir())
    r.update(stdout=len(data),logical=r["fileIO"]+sum(r["pipe"].values())+r["scanOutput"]+len(data))
    print("RRC1 "+json.dumps(dict(platform=sys.platform,**r),separators=(",",":")),flush=True)


def negative(root):
    sid="a"*32
    with tempfile.TemporaryDirectory(dir=root/"build/room-cuts") as d:
        p=Path(d)
        scan=PY+[root/"examples/room_scan.py",sid]
        # A distinct SDK producer provides a genuine closed reference.
        raw=(root/"prior-copy.rn1").read_bytes()
        assert sha256(raw).hexdigest()==PIN
        prior=p/"prior.rn1"
        prior.write_bytes(raw[:-1])
        call(p,scan,1)
        prior.write_bytes(raw)
        current=p/"current.rn1"
        current.write_bytes(raw)
        call(p,scan,1)
        current.unlink()
        row=p/"1.row"
        first=f"RRC1 {sid} 1 1 ".encode()+raw.splitlines(keepends=True)[1]
        for bad in [first[:-1],first.replace(b"a"*32,b"b"*32),first.replace(b" 1 1 RN",b" 2 1 RN"),b"x"*513]:
            row.write_bytes(bad)
            call(p,scan,1)
        row.write_bytes(first)
        assert json.loads(call(p,scan))["states"]==["committed"]+["gap"]*8
        assert prior.read_bytes()==raw


def main():
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as d:
        root=Path(d)/"kit"
        package=ROOT/"build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip"
        if not package.exists():
            package=Path(d)/"original.zip"
            package.write_bytes(build())
        unpack(package,ZIP,root)
        for file in ("room_paced.cpp","room_cuts.py","room_cut_worker.py","room_scan.py"):
            shutil.copyfile(ROOT/"examples"/file,root/"examples"/file)
        for target,src in [("room","room_observe"),("paced","room_paced")]:
            binary=compile_example(root,target,src)
            if root!=binary.parent:
                shutil.copyfile(binary,root/binary.name)
        # Preview 2's ordinary application and archive are independent of the new owner.
        result=json.loads(call(root,PY+["examples/room_delivery.py"]))
        original=root/"build/room-sdk"/(result["session"]+".rn1")
        assert sha256(original.read_bytes()).hexdigest()==PIN
        shutil.copyfile(original,root/"prior-copy.rn1")
        for case in ("normal","subscriber-before","subscriber-after","writer-torn","writer-before",
                     "writer-rename","writer-after","both-before","both-after"):
            for mode in ([False,True] if case in ("normal","both-before","both-after") else [True]):
                test(root,case,mode)
        negative(root)
        with ZipFile(package) as z:
            assert all((root/n).read_bytes()==z.read(n) for n in z.namelist())
        print("RRC1 PASS 12 runs, 6 negative files, original package and prior intact")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    main()
