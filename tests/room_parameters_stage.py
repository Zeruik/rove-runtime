# SPDX-License-Identifier: MIT
"""Validate the fixed Room SDK source before staging its read-only parameter snapshot."""
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from observation_package import EXT,unpack
from room_hosted import PY,run
from room_kit import PIN
from tools import room_kit
from room_events import project
from room_event_origin import exercise, export
from hashlib import sha256
from room_parameters import REQUESTS,EXPECTED,typed,guard


def prepare(kit):
    run("g++","-std=c++17","-O2","-Iinclude","examples/room_profile.cpp","-o","profile"+EXT,cwd=kit)
    def cli(*args):
        return json.loads(run(*PY,"examples/room_cli.py",*args,cwd=kit))
    original=cli("run","--history","--change","20","9")
    meta=cli("inspect",original["session"],"--pin",original["history"]["pin"])
    assert original["values"]==meta["values"]==[20,9]
    assert original["snapshots"][0]["period_ms"]==10 and len(original["samples"])==12
    assert meta["status"]=="complete" and meta["session"]==original["session"]
    snapshot={k:meta[k] for k in ("schema","mode","ticks","source","values","samples","scope","current")}
    for names,result in zip(REQUESTS,EXPECTED):
        assert typed(snapshot,names)==result
    for bad in (dict(values=[True,9]),dict(values=[20,0]),dict(current=True),dict(ticks=3)):
        try:
            typed({**snapshot,**bad},REQUESTS[0])
        except RuntimeError:
            continue
        raise AssertionError("invalid snapshot")
    try:
        guard()
    except RuntimeError:
        pass
    else:
        raise AssertionError("desktop refused")
    restarted=cli("run","--history","--change","20","9")
    next_meta=cli("inspect",restarted["session"],"--pin",restarted["history"]["pin"])
    assert next_meta["session"]!=meta["session"] and next_meta["pin"]!=meta["pin"]
    assert all(next_meta[k]==v for k,v in snapshot.items())
    assert cli("inspect",original["session"],"--pin",original["history"]["pin"])==meta
    traces=[meta["events"],next_meta["events"]]
    assert project(traces[0])==project(traces[1])
    a,b=traces[0]
    for bad in ([a],[b,a],[a,a],[a,dict(b,revision=2)],[a,dict(b,before=[100,8])]):
        try:
            project(bad)
        except RuntimeError:
            continue
        raise AssertionError("invalid event chain")
    print("Rove events",sys.platform,"two sealed sessions",project(traces[0]))
    body=export([meta,next_meta],project)
    reference=sha256(body).digest()
    for wrong in (meta,dict(next_meta,pin=meta["pin"]),dict(next_meta,current=True)):
        try:
            export([meta,wrong],project)
        except ValueError:
            continue
        raise AssertionError("ambiguous source")
    projected=project(traces[0])+project(traces[1])
    print("Local origins",sys.platform,exercise(projected,body,reference))
    from room_atomic import START,VALID,HELD,INVALID,counts,eligible
    raw=(kit/"build/profile-history"/meta["session"]/"room.rn1").read_bytes()
    assert all(not eligible(v) for v in (INVALID,[True,1],[9,7],[0,1],[1]))
    from room_managed import load
    from room_qos import fixture
    print("Late history",fixture(raw)[1])
    assert len(load(raw))==12
    try:
        load(raw[:-1])
    except RuntimeError:
        pass
    else:
        raise AssertionError("truncated source")
    totals=[counts(raw,v) for v in (START,VALID,HELD)]
    assert totals==[[5,5],[3,3],[0,0]]
    print("View filter",sys.platform,sha256(raw).hexdigest(),totals)
    from room_binding import exercise as verify_binding
    seals=[]
    for run_info,info in ((original,meta),(restarted,next_meta)):
        assert run_info["state"]=="closed" and info["current"] is False
        directory=kit/"build/profile-history"/info["session"]
        assert (directory/"room.rn1").read_bytes()==raw
        seals.append((directory/"sealed").read_bytes())
    verify_binding(seals,body,reference,sha256(raw).hexdigest())
    from room_binding import identities
    from room_read_cut import Trial
    from room_read_model import verify
    verify(identities(seals,body,reference,sha256(raw).hexdigest()),load(raw))
    race=Trial()
    for ticket in identities(seals,body,reference,sha256(raw).hexdigest()):
        rows=load(raw)
        race.gate.activate(ticket,rows)
        race.begin(ticket,rows)
        race.gate.deactivate()
        print("Local reader cut",sys.platform,json.dumps(race.finish()))
    print("RoomCancel",sys.platform,json.dumps(race.cancel_orders))
    print("Operations",sys.platform,json.dumps(race.operations))
    print("Late ACK",sys.platform,json.dumps(race.report))
    return snapshot,traces,body,reference,raw,seals


if __name__=="__main__":
    if not __debug__ or sys.argv[1:] not in ([],["stage"]):
        raise SystemExit("optional stage only")
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        folder=Path(tmp)
        kit=folder/"Profile"
        package=ROOT/"build"/("room-kit-"+room_kit.VERSION)/room_kit.NAME
        if not package.exists():
            package=room_kit.save(folder)
        unpack(package,PIN,kit)
        snapshot,traces,body,reference,archive,seals=prepare(kit)
    raw=json.dumps(snapshot,sort_keys=True,separators=(",",":"))
    print("Rove parameters",sys.platform,raw)
    if sys.argv[1:]:
        lab=ROOT/"build/room-lab"
        assert lab.resolve()==lab and (lab/"tests/room_nodes.py").is_file()
        with (lab/"room.json").open("x",encoding="ascii") as out:
            out.write(raw)
        with (lab/"tests/room_parameters.py").open("xb") as out:
            out.write((ROOT/"tests/room_parameters.py").read_bytes())
        with (lab/"events.json").open("x",encoding="ascii") as out:
            json.dump(traces,out)
        with (lab/"tests/room_events.py").open("xb") as out:
            out.write((ROOT/"tests/room_events.py").read_bytes())
        for name,data in (("filter.rn1",archive),
                          ("first.seal",seals[0]),("second.seal",seals[1]),
                          ("tests/room_binding.py",(ROOT/"tests/room_binding.py").read_bytes()),
                          ("tests/room_read_cut.py",(ROOT/"tests/room_read_cut.py").read_bytes()),
                          ("tests/room_read_model.py",(ROOT/"tests/room_read_model.py").read_bytes()),
                          ("tests/room_qos.py",(ROOT/"tests/room_qos.py").read_bytes()),
                          ("tests/room_application_pair.py",(ROOT/"tests/room_application_pair.py").read_bytes()),
                          ("tests/room_lifespan.py",(ROOT/"tests/room_lifespan.py").read_bytes()),
                          ("tests/room_managed.py",(ROOT/"tests/room_managed.py").read_bytes()),
                          ("tests/room_atomic.py",(ROOT/"tests/room_atomic.py").read_bytes()),
                          ("events.origin",body),("events.ref",reference),
                          ("tests/room_event_origin.py",(ROOT/"tests/room_event_origin.py").read_bytes())):
            with (lab/name).open("xb") as out:
                out.write(data)
