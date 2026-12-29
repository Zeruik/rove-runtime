# SPDX-License-Identifier: MIT
"""Deterministic identity checks without installing or loading any ROS runtime."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools.room_identity import Window,source_key
from tools.mcp_bundle import fixture
from examples import room_ros_history as rh


def exercise(profile):
    pairs=rh.project(profile,"1"*32,fixture(True))
    for item in pairs:
        msg=item["message"]
        kind=1 if "temperature" in msg else 2
        a,b=("a",1,kind),("b",1,kind)
        ka,kb=source_key(a,item),source_key(b,item)
        for order in ((a,b),(b,a)):
            win=Window(1,item,kind)
            altered=deepcopy(msg)
            altered["header"]["seq"]=12345
            assert win.bare(kind,altered)=="ambiguous"
            for label,key in ((a,None),(a,kb),(b,ka),(a,b""),(b,kb[:-1])):
                assert win.resolve(label,key,kind,msg)=="missing_or_wrong_key"
            foreign=deepcopy(item)
            foreign["key"]["session"]="2"*32
            assert win.resolve(a,source_key(a,foreign),kind,msg)=="missing_or_wrong_key"
            assert not win.cancel(("a",True,kind))
            assert win.resolve(("a",True,kind),ka,kind,msg)=="invalid_lane"
            other=deepcopy(msg)
            other["variance"]=1.0
            assert win.resolve(a,ka,kind,other)=="mismatch"
            for lane in order:
                assert win.resolve(lane,source_key(lane,item),kind,msg)=="history_match"
                assert not win.cancel(lane)
                assert win.resolve(lane,source_key(lane,item),kind,msg)=="duplicate"
            assert win.finish()==("history_match","history_match")
        win=Window(1,item,kind)
        assert win.cancel(a) and not win.cancel(a)
        assert win.resolve(a,ka,kind,msg)=="cancelled_unknown"
        assert win.bare(kind,msg)=="ambiguous"
        assert win.finish()==("cancelled_unknown","unresolved_unknown")
        assert win.resolve(b,kb,kind,msg)=="unresolved_unknown"
        newer=Window(2,item,kind)
        aa=("a",2,kind)
        assert newer.resolve(a,ka,kind,msg)=="wrong_lane_or_epoch"
        assert newer.resolve(aa,ka,kind,msg)=="missing_or_wrong_key"
        assert newer.resolve(aa,source_key(aa,item),kind,msg)=="history_match"
        assert newer.finish()==("history_match","unresolved_unknown")
    return len(pairs)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    rows={profile:exercise(profile) for profile in rh.PROFILES}
    p=subprocess.run([sys.executable,"-I","-B","-S",str(ROOT/"tests/room_case.py")],
                     timeout=8,capture_output=True)
    assert p.returncode!=0 and b"isolated lab required" in p.stderr
    print(json.dumps(dict(platform=sys.platform,rows=rows,rosRuntime=False,desktopRejected=True)))
