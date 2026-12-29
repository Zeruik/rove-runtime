# SPDX-License-Identifier: MIT
"""RHC1. Offline comparison for one fixed trusted Preview 2 synthetic session."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
if (ROOT/"rove_observation").is_dir():
    from rove_observation import room_delivery as room, observation_evidence as evidence
else:
    from tools import room_delivery as room, observation_evidence as evidence

check=room.check
PROFILES=("noetic","humble","jazzy")
TOPICS={1:("/room/temp","Temperature","temperature","mC",1000,-273150,100000),
        2:("/room/humidity","RelativeHumidity","relative_humidity","m%RH",100000,0,100000)}
PIN="820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"


def exact(obj,*keys):
    check(type(obj) is dict and set(obj)==set(keys),"field_set")


def integer(x,maximum):
    check(type(x) is int and 0<=x<=maximum,"integer_range")
    return x


def route(profile,kind):
    check(profile in PROFILES and type(kind) is int and kind in TOPICS,"profile_or_kind")
    topic,typename,*_=TOPICS[kind]
    return topic,("sensor_msgs/" if profile=="noetic" else "sensor_msgs/msg/")+typename


def fields(profile,topic,typename,message):
    """Field-only import. Nothing here proves the clock or receipt of a ROS message."""
    kind=next((k for k in TOPICS if route(profile,k)==(topic,typename)),None)
    check(kind is not None,"topic_type")
    _,_,field,unit,scale,low,high=TOPICS[kind]
    exact(message,"header",field,"variance")
    h=message["header"]
    legacy=profile=="noetic"
    exact(h,"stamp","frame_id",*(["seq"] if legacy else []))
    check(h["frame_id"]=="room_air","fixture_frame")
    stamp=h["stamp"]
    s,n=("secs","nsecs") if legacy else ("sec","nanosec")
    exact(stamp,s,n)
    sec=integer(stamp[s],2**(32 if legacy else 31)-1)
    stamp_ns=sec*10**9+integer(stamp[n],999999999)
    value,variance=message[field],message["variance"]
    check(type(variance) in (int,float) and variance==0,"variance_loss")
    check(type(value) is float and math.isfinite(value) and low/scale<=value<=high/scale,"range")
    scaled=round(value*scale)
    check(scaled/scale==value,"precision_loss")
    return dict(kind=kind,unit=unit,value=scaled,variance=None,stampNs=stamp_ns,
                headerSeq=integer(h["seq"],2**32-1) if legacy else None,
                clock="unknown",visibleNs=None,readerAtNs=None,timely=None,processing="unknown")


def archive(raw):
    check(type(raw) is bytes and len(raw)==389 and sha256(raw).hexdigest()==PIN,"archive_identity")
    rows=list(evidence.history(raw.splitlines(keepends=True)))
    check(len(rows)==9 and raw.splitlines()[-1]==b"END "+room.BODY.encode(),"seal")
    return rows


def project(profile,session,raw):
    """Side keys identify the local source only. No visibility in the ROS fields."""
    room.Scope(room.BODY,session,room.SLOTS)
    rows=[]
    for row in archive(raw):
        kind=row["kind"]
        topic,typename=route(profile,kind)
        _,_,field,unit,scale,*_=TOPICS[kind]
        check(row["event"]=="history" and unit==row["unit"],"unit")
        sec,ns=divmod(row["capture"],10**9)
        h=dict(frame_id="room_air",stamp=dict(sec=sec,nanosec=ns))
        if profile=="noetic":
            h.update(seq=row["seq"],stamp=dict(secs=sec,nsecs=ns))
        msg={"header":h,field:row["value"]/scale,"variance":0.0}
        key=dict(schema="RHC1",profile=profile,session=session,archive=PIN,clock="sim_ns",
                 topic=topic,type=typename,seq=row["seq"])
        rows.append(dict(key=key,message=msg))
    return rows


def _compare(profile,session,raw,batch,reports):
    """Independent source and session required. Never produces live events."""
    expected=project(profile,session,raw)
    check(type(batch) is list and len(batch)==len(expected),"coverage")
    result=[]
    for item,ref,row in zip(batch,expected,archive(raw)):
        exact(item,"key","message")
        key=item["key"]
        check(type(key) is dict and key==ref["key"] and type(key["seq"]) is int,"binding")
        bare=fields(profile,key["topic"],key["type"],item["message"])
        check(item["message"]==ref["message"] and bare["value"]==row["value"]
              and bare["stampNs"]==row["capture"],"original_mismatch")
        readers={}
        for name,kind in room.SLOTS:
            if kind!=row["kind"]:
                continue
            if reports is None:
                readers[name]=dict(delivery="unknown",processing="unknown",takenNs=None)
            else:
                report=reports[name]
                fact=report["facts"][row["seq"]]
                readers[name]=dict(delivery=fact["delivery"],processing=fact["processing"],
                    takenNs=fact.get("at") if fact["delivery"]=="delivered" else None,
                    terminal=report["terminal"])
        result.append(dict(event="history",seq=row["seq"],fieldsOnly=bare,
                           local=dict(clock="sim_ns",captureNs=row["capture"],visibleNs=row["visible"],
                                      sourceExpired=row["visible"]-row["capture"]>=8000000,readers=readers)))
    return result


def inspect(profile,session,*,archive_only=False,batch=None):
    scope=room.Scope(room.BODY,session,room.SLOTS)
    for folder in (room.BASE.parent,room.BASE):
        evidence._directory(folder)
    check(room.BASE.resolve()==room.BASE,"unexpected_root")
    if archive_only:
        raw=evidence._regular(room.BASE/(session+".rn1"),389)
        reports=None
    else:
        root,_=room.locate(session)
        state=room.cuts.inspect(root,scope)
        check(state["joined"] is not None,"unverified_cut")
        raw=evidence._regular(root/"archive.rn1",389)
        hashes=[sha256(raw).hexdigest()]
        reports={}
        for name,_ in room.SLOTS:
            folder=root/name
            evidence._directory(folder)
            blobs=[evidence._regular(folder/file,131072) for file in ("events","marks")]
            hashes.extend(sha256(b).hexdigest() for b in blobs)
            view=evidence.Snapshot(*blobs).validate(raw,scope.binding(name))
            check(not view["ignored_tail_bytes"] and view["terminal"] in ("end","revoked")
                  and not state["joined"]["readers"][name]["failure"]
                  and not state["joined"]["readers"][name]["rejected"],"incomplete_reader")
            reports[name]=view
        check(sha256(room.live.j.encode(hashes)).hexdigest()==state["joined"]["seal"],"changed_snapshot")
    if batch is None:
        batch=project(profile,session,raw)
    rows=_compare(profile,session,raw,batch,reports)
    return dict(schema="RHC1",profile=profile,scope="offline_fields",retry=False,current="unknown",
                archive=PIN,rows=rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",choices=PROFILES)
    parser.add_argument("session")
    parser.add_argument("--archive-only",action="store_true")
    args=parser.parse_args()
    try:
        print(json.dumps(inspect(args.profile,args.session,archive_only=args.archive_only)))
    except (ValueError,OSError,RecursionError):
        sys.exit("Unverified room history. No delivery inferred.")
