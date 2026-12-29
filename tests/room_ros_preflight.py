# SPDX-License-Identifier: MIT
"""Review local text-only definitions and run the pinned room archive on this OS."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
import room_ros_stage as stage
from observation_package import compile_example,run


def definitions():
    pins=json.loads((ROOT/"evidence/room-ros-definitions.json").read_text(encoding="utf8"))
    seen=set()
    for row in pins:
        ref,name=row["ref"],Path(row["path"]).name
        legacy=ref=="noetic-devel"
        assert ref in ("humble","jazzy","noetic-devel") and name in (
            "Temperature.msg","RelativeHumidity.msg","Header.msg","Time.msg")
        assert (ref,name) not in seen
        seen.add((ref,name))
        raw=(ROOT/"build/rhc-defs"/(ref+name)).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==row["sha256"]
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["blob"]
        fields=[line.split("#")[0].split() for line in raw.decode().splitlines()]
        if name=="Header.msg":
            spec=["uint32 seq","time stamp"] if legacy else ["builtin_interfaces/Time stamp"]
            spec.append("string frame_id")
        elif name=="Time.msg":
            assert not legacy
            spec=["int32 sec","uint32 nanosec"]
        else:
            field="temperature" if name=="Temperature.msg" else "relative_humidity"
            spec=["Header header" if legacy else "std_msgs/Header header","float64 "+field,"float64 variance"]
        assert [f for f in fields if f]==[s.split() for s in spec]
    assert len(seen)==11


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    definitions()
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as folder:
        stage.WORK=Path(folder)/"source"
        stage.LAB=Path(folder)/"lab"
        stage.prepare()
        compile_example(stage.WORK,"room","room_observe")
        py=[sys.executable,"-I","-B","-S"]
        outcome=json.loads(run(py+["examples/room_delivery.py","--evidence"],cwd=stage.WORK))
        assert outcome["persistence"]["complete"]
        stage.stage()
        failed=run(py+["tests/room_nodes.py"],cwd=stage.LAB,reject=True)
        assert b"isolated lab required" in failed.stderr
        for profile in ("noetic","jazzy","humble"):
            result=json.loads(run(py+["examples/room_ros_history.py",profile,outcome["session"]],cwd=stage.LAB))
            stage.validate(result)
        print(json.dumps(dict(platform=sys.platform,officialDefinitions=11,localROS=False,
                              isolationRejected=True,readerFactsMatched=True)))
