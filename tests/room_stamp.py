# SPDX-License-Identifier: MIT
"""Controlled 1 ns boundary counterexample using the ordinary RN1 engine and RVF mapper."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from examples import room_ros_history as rh
from tools import ros_fields as rvf
from tools.mcp_bundle import fixture
from tools.rove_node import Node,Intent


def compare():
    rows=fixture(True).splitlines(keepends=True)[1:-1]
    results=[]
    mapped=[]
    for visible in (37999999,38000000):
        engine=Node({1:Intent(),2:Intent()})
        counterfactual=rows.copy()
        counterfactual[5]=f"RN1 lab 1 4 30000000 {visible} 21300\n".encode()
        events=[e for line in counterfactual for e in engine.feed(line)]
        assert len(events)==9
        sample=events[5]
        assert sample["seq"]==4 and sample["capture"]==30000000 and sample["kind"]==1
        results.append([sample["visible"],sample["event"]])
        frame=rvf.frame(1,sample["seq"],sample["capture"],sample["value"]/1000,0.0)
        pair=[]
        for gen in (1,2):
            message=rvf.to_ros(frame,gen)
            assert rvf.from_ros(message,gen,None if gen==1 else 4)==frame
            pair.append(message)
        mapped.append(pair)
    assert results==[[37999999,"measurement"],[38000000,"late"]] and mapped[0]==mapped[1]
    for profile in rh.PROFILES:
        topic,typename=rh.route(profile,1)
        payload=mapped[0][int(profile!="noetic")]
        try:
            rh.fields(profile,topic,typename,payload)
        except ValueError as exc:
            assert str(exc)=="fixture_frame"
        else:
            raise AssertionError("lab_probe and room_air are different contracts")
        reference=rh.project(profile,"1"*32,fixture(True))[5]["message"]
        assert reference["temperature"]==payload["temperature"]
        assert reference["header"]["stamp"]==payload["header"]["stamp"]
        assert rh.fields(profile,topic,typename,reference)["timely"] is None
    return dict(platform=sys.platform,source=results,fieldPairsEqual=True,
                frameMismatchRejected=True,rosVisibility=None,rosRuntime=False)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    print(json.dumps(compare()))
