#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline semantic checks plus a real private worker path. No ROS runtime."""
import argparse
import copy
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import link
import ros_fields as mapping

checks = 0


def check(ok):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(checks)


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        check(True)
        return
    raise AssertionError("accepted invalid input")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--exe", type=Path, required=True)
    exe = p.parse_args().exe.resolve(strict=True)
    for tries in (-1,3,False):
        reject(link.run,exe,1,0,0,0,tries)
    for value in (-1,0,61,float("inf"),float("nan")):
        reject(link.Channel,exe,"graph",0,0,value)
    for generation in (1, 2):
        max_sec = 2**(32 if generation == 1 else 31) - 1
        for t in (0, 999_999_999, max_sec * 1_000_000_000 + 999_999_999):
            for x in (-273.15, -0.0, 0, 10000):
                data = link.frame(1, 17, t, x, 0)
                message = mapping.to_ros(data,generation)
                side = None if generation == 1 else 17
                check(mapping.from_ros(message,generation,side) == data)
                check(message["variance"] == 0 and message["header"]["frame_id"] == "lab_probe")
                check(("seq" in message["header"]) == (generation == 1))
        bad_stamp = link.frame(1,17,(max_sec+1)*1_000_000_000)
        reject(mapping.to_ros,bad_stamp,generation)
        reject(mapping.to_ros,data[:-1],generation)
        reject(mapping.to_ros,data[:-1]+bytes([data[-1]^1]),generation)
        reject(mapping.from_ros,message,generation,1 if generation == 1 else None)
        for field, bad in [("temperature", math.nan),("variance", -1),("variance", math.inf),
                           ("temperature", True),("temperature", "22"),("unexpected", 1)]:
            reject(mapping.from_ros,{**message, field:bad},generation,side)
        for key, value in (("frame_id","other"),("unknown",2)):
            broken = copy.deepcopy(message)
            broken["header"][key] = value
            reject(mapping.from_ros,broken,generation,side)
        for sec, sub in ((-1,0),(max_sec+1,0),(0,1_000_000_000),(0,-1),(False,0)):
            broken = copy.deepcopy(message)
            broken["header"]["stamp"] = ({"sec":sec,"nanosec":sub} if generation == 2
                                           else {"secs":sec,"nsecs":sub})
            reject(mapping.from_ros,broken,generation,side)
    reject(mapping.to_ros,link.frame(1,2**32),1)
    reject(mapping.trigger_request,{"unsafe":False},1)
    reject(mapping.trigger_result,link.frame(4,2),1)
    channel = link.Channel(exe)
    try:
        ping = mapping.trigger_request({},45)
        pong = channel.send(ping)
        check(mapping.trigger_result(pong,45) == {"success":True,"message":"active"})
        for seq in range(1,3):
            sample = link.frame(1,seq,seq*500_000,21.75,0.04)
            fields = mapping.to_ros(sample,seq)
            restored = mapping.from_ros(fields,seq,seq if seq == 2 else None)
            reply = channel.send(restored)
            link.expect(reply,restored)
            check(reply == link.frame(2,seq,seq*500_000,21.75,0.04))
        stats = channel.close()
        check(stats["delivered"] == 2)
    finally:
        if not channel.done.is_set():
            channel.close(abort=True)
    request = link.frame(1,3)
    for bad in [link.frame(4,3),link.frame(2,2),link.frame(2,4),link.frame(2,3,1),
                link.frame(2,3,0,0.01),link.frame(2,3)[:-1],link.frame(2,3)+b"!"]:
        reject(link.expect,bad,request)
    retry = link.run(exe,10,lose_ack=3)
    check(retry["confirmed"] == 10 and retry["final_worker"]["retries"] == 1
          and retry["final_worker"]["delivered"] == 10)
    resumed = link.run(exe,10,restart_at=6)
    check(resumed["confirmed"] == 10 and resumed["restarts"] == 1
          and resumed["final_worker"]["delivered"] == 5)
    cancel = link.run(exe,10,cancel_at=3)
    check(cancel["status"] == "cancelled" and cancel["confirmed"] == 3)
    try:
        link.run(exe,4,restart_at=2,retries=0)
    except (BrokenPipeError, ConnectionResetError):
        check(True)
    else:
        raise AssertionError("retry budget ignored")
    print(json.dumps({"suite":"offline_mapping_and_ipc","checks":checks,
                      "platform":sys.platform,"ros_live":False}))


if __name__ == "__main__":
    main()
