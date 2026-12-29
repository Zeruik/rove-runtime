# SPDX-License-Identifier: MIT
"""Offline RHC1 regression. Only the frozen local Preview 2 kit and trusted synthetic inputs."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from observation_package import compile_example,unpack,run
from room_fields import official,PINS

ZIP="a4b39f767a0b2b1243bb7770f445c675ea09f6c48dc1a4b4d6aa0e2891142367"
PY=[sys.executable,"-I","-B","-S"]


def check(base):
    official(ROOT/"build/ros-humidity")
    kit=base/"kit"
    unpack(ROOT/"build/obs-preview2/public/rove-observation-sdk-v1-preview.2.zip",ZIP,kit)
    name="examples/room_ros_history.py"
    (kit/name).write_bytes((ROOT/name).read_bytes())
    sys.path.insert(0,str(kit))
    from examples import room_ros_history as rh
    assert kit in Path(rh.room.__file__).parents
    exe=compile_example(kit,"room","room_observe")
    assert exe.parent==kit
    lesson=PY+["examples/room_delivery.py"]
    normal=json.loads(run(lesson,cwd=kit))
    opt=json.loads(run(lesson+["--evidence"],cwd=kit))
    assert normal["values"]==opt["values"] and normal["persistence"] is None
    assert opt["persistence"]["complete"]
    session=opt["session"]
    root=kit/"build/room-sdk"
    evidence=root/session
    raw=(evidence/"archive.rn1").read_bytes()
    assert raw==(root/(normal["session"]+".rn1")).read_bytes()
    assert sha256(raw).hexdigest()==rh.PIN and session!=normal["session"]
    before={p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
    results={}
    for profile in ("noetic","humble","jazzy"):
        cli=PY+[name,profile]
        basic=json.loads(run(cli+[normal["session"],"--archive-only"],cwd=kit))
        verified=json.loads(run(cli+[session],cwd=kit))
        assert basic["scope"]==verified["scope"]=="offline_fields" and not verified["retry"]
        assert len(basic["rows"])==len(verified["rows"])==9
        batch=rh.project(profile,session,raw)
        assert rh.inspect(profile,session,batch=json.loads(json.dumps(batch)))==verified
        for a,b in zip(basic["rows"],verified["rows"]):
            assert a["event"]==b["event"]=="history"
            bare=a["fieldsOnly"]
            assert b["fieldsOnly"]==bare and bare["clock"]=="unknown" and bare["variance"] is None
            assert bare["visibleNs"] is bare["readerAtNs"] is bare["timely"] is None
            assert bare["processing"]=="unknown"
            assert bare["headerSeq"]==(a["seq"] if profile=="noetic" else None)
            assert all(v["delivery"]=="unknown" and v["processing"]=="unknown"
                       for v in a["local"]["readers"].values())
        temps=[r["local"] for r in verified["rows"] if r["fieldsOnly"]["kind"]==1]
        hum=[r["local"]["readers"]["humidity"] for r in verified["rows"] if r["fieldsOnly"]["kind"]==2]
        assert [i["message"]["temperature"] for i in batch if "temperature" in i["message"]]==[
            21.,21.1,21.2,21.3,21.4,21.5]
        assert [i["message"]["relative_humidity"] for i in batch if "relative_humidity" in i["message"]]==[
            .45,.451,.452]
        assert [(r["captureNs"],r["visibleNs"]) for r in temps]==[
            (0,1000000),(10000000,11000000),(20000000,21000000),(30000000,38000000),
            (40000000,41000000),(50000000,51000000)]
        assert [r["sourceExpired"] for r in temps]==[False,False,False,True,False,False]
        fast=[r["readers"]["ordinary"] for r in temps]
        assert [r["delivery"] for r in fast]==["delivered"]*3+["expired"]+["delivered"]*2
        assert fast[1]["processing"]=="unknown" and fast[3]["takenNs"] is None
        assert sum(r["processing"]=="confirmed" for r in fast)==4
        assert all(r["readers"]["lagging"]["delivery"]=="gap" for r in temps)
        assert [r["delivery"] for r in hum]==["delivered","delivered","unknown"]
        assert [r["processing"] for r in hum]==["confirmed","unknown","unknown"]
        assert all(r["terminal"]=="revoked" for r in hum)
        cases={}
        def reject(label,changed):
            try:
                rh.inspect(profile,session,batch=changed)
            except ValueError as exc:
                cases[label]=str(exc)
                return
            raise AssertionError(label)
        reject("lost",batch[:-1])
        reject("duplicate",batch[:-1]+[batch[0]])
        reject("clockCollision",[batch[1],batch[0]]+batch[2:])
        reject("otherSession",rh.project(profile,normal["session"],raw))
        for label,i,path,v in [
            ("prediction",0,"key.schema","prediction"),("clock",0,"key.clock","wall"),
            ("wrongKind",0,"key.topic","/room/humidity"),("boolean",0,"key.seq",True),
            ("injectedVisibility",0,"message.visible",0),("humidityPercent",1,"message.relative_humidity",45.0),
            ("nonFinite",1,"message.relative_humidity",float("nan")),
            ("temperatureScale",0,"message.temperature",21000.0),("precision",0,"message.temperature",21.0001),
            ("variance",0,"message.variance",0.1),("sameStampNewValue",0,"message.temperature",22.0),
            ("frame",1,"message.header.frame_id","other"),("sequence",0,"message.header.seq",99),
            ("stamp",0,"message.header.stamp."+("nsecs" if profile=="noetic" else "nanosec"),1000000000),
            ("otherProfile",0,"key.profile","humble" if profile=="jazzy" else "jazzy")]:
            change=deepcopy(batch)
            target=change[i]
            *parts,last=path.split(".")
            for k in parts:
                target=target[k]
            target[last]=v
            reject(label,change)
        results[profile]=dict(offline=True,rawVisibilityUnknown=9,sourceExpired=1,
            ordinaryConfirmed=4,laggingGaps=6,humidityDeliveryUnknown=1,rejected=cases)
    assert before=={p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
    for arg in ("..",normal["session"],"A"+session[1:]):
        assert not run(PY+[name,"jazzy",arg],cwd=kit,reject=True).stdout
    # Disposable copies only. Neither component may silently substitute for the other.
    for path in (evidence/"counts",evidence/"ordinary/marks",evidence/"archive.rn1"):
        path.write_bytes(before[path][:-1])
        assert not run(PY+[name,"jazzy",session],cwd=kit,reject=True).stdout
        path.write_bytes(before[path])
    assert before=={p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
    return dict(platform=sys.platform,python=sys.version.split()[0],package=ZIP,
                officialFiles=sorted(PINS),rosNodes=False,humbleDefinitions=False,
                archive=rh.PIN,profiles=results,negativeCli=6)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT/"build",prefix="rhc-") as base:
        print(json.dumps(check(Path(base)),separators=(",",":")))
