# SPDX-License-Identifier: MIT
"""Prepare a fixed, read-only, synthetic history for isolated ROS tests only."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile
from io import BytesIO

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools import room_bundle

PIN="a4b39f767a0b2b1243bb7770f445c675ea09f6c48dc1a4b4d6aa0e2891142367"
WORK=ROOT/"build/room-source"
LAB=ROOT/"build/room-lab"
MODULES=("room_delivery","recovery_counts","live_progress","async_evidence","receipt_journal",
         "receipt_witness","observation_evidence","observation_receipts","rove_node")


def prepare():
    WORK.parent.mkdir(exist_ok=True)
    blob=room_bundle.build()
    if sha256(blob).hexdigest()!=PIN:
        raise ValueError("kit mismatch")
    WORK.mkdir()
    with ZipFile(BytesIO(blob)) as z:
        z.extractall(WORK)


def stage():
    from examples import room_ros_history as rh
    source=WORK/"build/room-sdk"
    session,=source.iterdir()
    rh.room.Scope(rh.room.BODY,session.name,rh.room.SLOTS)
    LAB.mkdir()
    for sub in ("examples","tools","tests"):
        (LAB/sub).mkdir()
        (LAB/sub/"__init__.py").touch()
    for mod in MODULES:
        shutil.copyfile(WORK/"rove_observation"/(mod+".py"),LAB/"tools"/(mod+".py"))
    for rel in ("examples/room_ros_history.py","tests/room_nodes.py",
                "tests/room_case.py","tests/room_overlap.py","tools/room_identity.py",
                "tests/room_shared.py","tools/room_envelope.py"):
        shutil.copyfile(ROOT/rel,LAB/rel)
    for p in LAB.rglob("*.py"):
        ast.parse(p.read_text(encoding="utf8"),feature_version=(3,8))
    folder=LAB/"build/room-sdk"/session.name
    folder.mkdir(parents=True)
    for rel in ["counts","archive.rn1"]+[k+"/"+f for k,_ in rh.room.SLOTS for f in ("events","marks")]:
        original=session/rel
        if original.resolve()!=original or not original.is_file():
            raise ValueError("session file")
        target=folder/rel
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(original,target)
    rh.room.BASE=folder.parent
    for profile in rh.PROFILES:
        result=rh.inspect(profile,session.name)
        validate(result)
    print(json.dumps(dict(kit=PIN,archive=result["archive"],profiles=rh.PROFILES,rows=len(result["rows"]))))


def validate(result):
    rows=result["rows"]
    temps=[x["local"] for x in rows if x["fieldsOnly"]["kind"]==1]
    humidity=[x["local"]["readers"]["humidity"] for x in rows if x["fieldsOnly"]["kind"]==2]
    ok=(len(temps)==6 and len(humidity)==3 and all(x["fieldsOnly"]["timely"] is None for x in rows)
        and [r["sourceExpired"] for r in temps]==[False,False,False,True,False,False]
        and all(r["readers"]["lagging"]["delivery"]=="gap" for r in temps)
        and [r["readers"]["ordinary"]["processing"] for r in temps]==
            ["confirmed","unknown","confirmed","not_invoked","confirmed","confirmed"]
        and [r["processing"] for r in humidity]==["confirmed","unknown","unknown"]
        and humidity[-1]["delivery"]=="unknown" and humidity[-1]["terminal"]=="revoked")
    if not ok:
        raise ValueError("local history mismatch")


if __name__=="__main__":
    if sys.argv[1:]==["prepare"]:
        prepare()
    elif sys.argv[1:]==["stage"]:
        stage()
    else:
        raise SystemExit("prepare or stage")
