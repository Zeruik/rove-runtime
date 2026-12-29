# SPDX-License-Identifier: MIT
"""Independent closed-output acceptance. Only fixed local SDK kit and examples."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from room_restart import PY, PIN, ZIP, call, compile_example, EXT, installed, run


def build_kit(root):
    package = installed(root)
    for name in ("room_consumer.cpp","room_paced.cpp","room_resume.py"):
        shutil.copyfile(ROOT/"examples"/name, root/"examples"/name)
    for name in ("paced","consumer"):
        binary = compile_example(root, name, "room_"+name)
        if binary.parent != root:
            shutil.copyfile(binary,root/binary.name)
    return package


def assess(root, flags):
    data = call(root,PY+["examples/room_resume.py",*flags])
    r = json.loads(data)
    rejoin, receipts = "--rejoin" in flags, "--evidence" in flags
    times = r.pop("hostNs")
    sid = r.pop("session")
    assert 0 < times["exit"] < 1000000000 and times["complete"] >= 2500000000
    assert times["exit"] < times["humidity2"] < times["complete"]
    assert r["schema"]=="RSC1" and r["rejoined"]==rejoin and r["retry"] is False
    assert r["unknownInterrupted"]==2 and r["humidity"]==[1,2,3]
    assert r["historyRows"]==9 and r["archive"]==PIN and r["stored"]==389
    assert r["sourcePipe"]==491 and r["archiveIO"]==1167
    if rejoin:
        assert times["humidity2"] < times["rejoined"] < 1500000000
        assert r["entered"]==[[1,1],[1,2],[2,5],[2,6]]
        assert r["missing"]==[[3,3,{"offline":1}]] and r["expired"]==[4]
        assert r["readerState"]=="closed" and not r["cancelledTail"]
    else:
        assert r["entered"]==[[1,1],[1,2]] and r["readerState"]=="cancelled"
        assert r["cancelledTail"]==[3,4,5,6] and not r["missing"] and not r["expired"]
    assert r["tickets"]==([[1,1,"confirmed"],[1,2,"unknown"],[2,5,"confirmed"],
                           [2,6,"confirmed"]] if receipts else None)
    directory = root/"build/room-resume"
    assert list(directory.glob(sid+".*"))==[directory/(sid+".rn1")]
    raw = (directory/(sid+".rn1")).read_bytes()
    assert sha256(raw).hexdigest()==PIN
    # Independently reconstruct the callback byte totals, including both READY messages.
    total = 0
    for gen in range(1, 3 if rejoin else 2):
        hello = f"{sid} {gen} {int(receipts)}\n"
        total += len(hello)*2+6
        for n in ([1,2] if gen==1 else [5,6]):
            key = f"{sid} {gen} {n}"
            total += len(key+" 21000\n")+len("ENTER "+key+"\n")
            if receipts and n!=2:
                total += len("DONE "+key+" 21000\n")
    assert r["consumerPipe"]==total
    r.update(hostNs=times,stdout=len(data),logical=1658+total+len(data))
    return sid,raw,r


def main():
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as work:
        root = Path(work)/"kit"
        package = build_kit(root)
        # Compare directly with the original Preview 2 publisher via RSR1.
        _,old,_ = run(root, False)
        arms = [assess(root,args) for args in ([],["--rejoin"],["--rejoin","--evidence"])]
        assert len({sid for sid,_,_ in arms})==3 and all(raw==old.read_bytes() for _,raw,_ in arms)
        for mode in ("foreign","replay","stale"):
            hello = "a"*32+" 2 1\n"
            key = {"foreign":"b"*32+" 2 5","replay":"a"*32+" 2 2","stale":"a"*32+" 1 5"}[mode]
            out = call(root,[root/("consumer"+EXT)],4,(hello+key+" 21400\n").encode())
            assert out==("READY "+hello).encode()
        with ZipFile(package) as original:
            assert all((root/n).read_bytes()==original.read(n) for n in original.namelist())
        print("RSC1 "+json.dumps(dict(platform=sys.platform,preview2=ZIP,rejected=3,
             arms=[r for _,_,r in arms]),separators=(",",":")))


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    main()
