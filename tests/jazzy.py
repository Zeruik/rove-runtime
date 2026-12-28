#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent ROS 2 peer. The bridge and native worker run in separate processes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    if (sys.platform != "linux" or os.geteuid() == 0 or set(os.listdir("/sys/class/net"))!={"lo"}
            or os.environ.get("ROS_DOMAIN_ID") != "47"
            or os.environ.get("ROS_DISTRO") not in ("jazzy", "humble")
            or (os.environ["ROS_DISTRO"] == "humble" and os.environ.get("ROS_LOCALHOST_ONLY") != "1")
            or os.environ.get("RMW_IMPLEMENTATION")!="rmw_fastrtps_cpp"
            or os.environ.get("ROS_AUTOMATIC_DISCOVERY_RANGE")!="LOCALHOST"
            or os.environ.get("ROS_STATIC_PEERS")):
        raise SystemExit("Loopback-only unprivileged Jazzy/Humble sandbox required")
    import rclpy
    from rclpy.qos import qos_profile_sensor_data, QoSProfile, ReliabilityPolicy
    if os.environ["ROS_DISTRO"] == "humble":
        from rclpy.qos_event import SubscriptionEventCallbacks
    else:
        from rclpy.event_handler import SubscriptionEventCallbacks
    from sensor_msgs.msg import Temperature
    from std_srvs.srv import Trigger

    p = argparse.ArgumentParser()
    p.add_argument("--exe",type=Path,required=True)
    p.add_argument("--count",type=int,default=1000)
    p.add_argument("--lesson", type=Path, help="verified SDK recording for reverse samples")
    args = p.parse_args()
    if not 10 <= args.count <= 1000 or args.count%10:
        p.error("invalid count")
    exe = args.exe.resolve(strict=True)
    oracle = subprocess.check_output([exe,"demo","--scene","greenhouse","--count",
                                      str(args.count),"--json"],timeout=15)
    rows = [json.loads(s) for s in oracle.splitlines()]
    if len(rows)!=args.count+1 or rows[-1]["delivered"]!=args.count:
        raise RuntimeError("native oracle")
    fixture = []
    if args.lesson:
        path = args.lesson
        if (path.is_symlink() or not path.is_file() or path.stat().st_size != 1456 or
                hashlib.sha256(path.read_bytes()).hexdigest() !=
                "5eec10e9e0a44c155dafd8523025a9a6a8d7ac167755bc901681a09db1789fb6"):
            raise RuntimeError("expected fixed SDK recording")
        raw = subprocess.check_output([exe, "replay", "--input", args.lesson, "--json"], timeout=15)
        fixture = [json.loads(line) for line in raw.splitlines()]
        if len(fixture) != 31 or fixture.pop()["delivered"] != 30:
            raise RuntimeError("bad SDK recording")
        for i, row in enumerate(fixture, 1):
            if row != dict(event="sample", sequence=i, stamp_ns=i*10**9+250000000,
                           celsius=18+(i*7 % 60)/8, variance=0):
                raise RuntimeError("unexpected SDK sample")
    rclpy.init(args=[])
    node = rclpy.create_node("independent_temperature_peer",enable_rosout=False,
                             start_parameter_services=False)
    peer = None
    received = 0
    futures = []
    incompatible = []
    prohibited = []
    try:
        client = node.create_client(Trigger,"/rove_lab/health")
        reverse = node.create_publisher(Temperature,"/rove_lab/in",qos_profile_sensor_data)
        def accept(message):
            nonlocal received
            expected = rows[received]
            seq = received+1
            ns = message.header.stamp.sec*1_000_000_000 + message.header.stamp.nanosec
            if (expected["sequence"] != seq or ns != expected["stamp_ns"] or
                    message.header.frame_id!="lab_probe" or
                    message.temperature!=expected["celsius"] or
                    message.variance!=expected["variance"]):
                raise RuntimeError(("forward mismatch",seq))
            other = Temperature()
            other.header.frame_id = "lab_probe"
            if seq <= len(fixture):
                sample = fixture[seq-1]
                if sample["sequence"] != seq:
                    raise RuntimeError("SDK sequence")
                other.header.stamp.sec, other.header.stamp.nanosec = divmod(sample["stamp_ns"], 10**9)
                # JSON may encode whole-valued doubles as integers. ROS Python
                # checks PyFloat even for zero variance at serialization.
                other.temperature = float(sample["celsius"])
                other.variance = float(sample["variance"])
            else:
                other.header.stamp.sec = seq
                other.header.stamp.nanosec = 250_000_000
                other.temperature = 18.0 + (seq*7 % 60)/8
                other.variance = 0.0
            reverse.publish(other)
            if seq % 10 == 0:
                futures.append(client.call_async(Trigger.Request()))
            received += 1

        node.create_subscription(Temperature,"/rove_lab/out",accept,qos_profile_sensor_data)
        # Separate negative channel. Require an actual incompatible-QoS event.
        wrong = QoSProfile(depth=5,reliability=ReliabilityPolicy.RELIABLE)
        negative_pub = node.create_publisher(Temperature,"/rove_lab/qos_negative",
                                             qos_profile_sensor_data)
        node.create_subscription(Temperature,"/rove_lab/qos_negative",
                                 lambda m:prohibited.append(True),wrong,
                                 event_callbacks=SubscriptionEventCallbacks(
                                     incompatible_qos=lambda e:incompatible.append(e.total_count)))
        peer = subprocess.Popen([sys.executable,"-s","-B",ROOT/"adapters/jazzy.py","--exe",exe,
                                 "--count",str(args.count)],stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT,text=True)
        end = time.monotonic()+args.count/10+65
        next_negative = 0.0
        while time.monotonic() < end:
            rclpy.spin_once(node,timeout_sec=0.02)
            if time.monotonic() >= next_negative:
                negative_pub.publish(Temperature())
                next_negative = time.monotonic()+1.0
            if received==args.count and all(f.done() for f in futures):
                break
            if peer.poll() is not None:
                raise RuntimeError(("adapter stopped",received,peer.stdout.read()[-2000:]))
        else:
            raise RuntimeError(("peer timeout",received,len(futures)))
        output,_ = peer.communicate(timeout=15)
        print(output.strip(),flush=True)
        if peer.returncode or len(futures)!=args.count//10:
            raise RuntimeError("adapter response count")
        for f in futures:
            result = f.result()
            if not result.success or result.message!="active":
                raise RuntimeError("health response mismatch")
        if prohibited or not incompatible or negative_pub.get_subscription_count():
            raise RuntimeError(("QoS negative",len(prohibited),incompatible))
        print(json.dumps({"peer":"independent_rclpy","received":received,"sent":received,"sdk_samples":min(received,len(fixture)),
                          "health":len(futures),"negative_qos_events":max(incompatible),
                          "unexpected_deliveries":len(prohibited),"target_hz":10,
                          "rmw":os.environ["RMW_IMPLEMENTATION"]}),flush=True)
    finally:
        if peer and peer.poll() is None:
            peer.kill()
            peer.wait()
        node.destroy_node()
        rclpy.shutdown()


if __name__=="__main__":
    main()
