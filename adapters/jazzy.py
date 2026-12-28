#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Restricted ROS 2 Jazzy/Humble simulation adapter. Use the isolated CI container only."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from link import Channel, expect
from ros_fields import from_ros, to_ros, trigger_request, trigger_result


def require_isolation():
    if (sys.platform != "linux" or os.geteuid() == 0 or
            set(os.listdir("/sys/class/net")) != {"lo"} or
            os.environ.get("ROS_DISTRO") not in ("jazzy", "humble") or
            (os.environ["ROS_DISTRO"] == "humble" and os.environ.get("ROS_LOCALHOST_ONLY") != "1") or
            os.environ.get("RMW_IMPLEMENTATION") != "rmw_fastrtps_cpp" or
            os.environ.get("ROS_AUTOMATIC_DISCOVERY_RANGE") != "LOCALHOST" or
            os.environ.get("ROS_STATIC_PEERS") or os.environ.get("ROS_DOMAIN_ID") != "47"):
        raise SystemExit("Refusing to start outside the isolated Jazzy/Humble simulation environment")


def main():
    require_isolation()
    import rclpy
    from rclpy.qos import qos_profile_sensor_data
    from sensor_msgs.msg import Temperature
    from std_srvs.srv import Trigger

    p = argparse.ArgumentParser()
    p.add_argument("--exe",type=Path,required=True)
    p.add_argument("--count",type=int,default=1000)
    args = p.parse_args()
    if args.count < 10 or args.count > 1000 or args.count % 10:
        p.error("count must be a multiple of ten, 10..1000")
    exe = args.exe.resolve(strict=True)
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp)/"native.rvr"
        subprocess.run([exe,"demo","--scene","greenhouse","--count",str(args.count),
                        "--record",file,"--json"],stdout=subprocess.DEVNULL,timeout=20,check=True)
        subprocess.run([exe,"replay","--input",file,"--json"],stdout=subprocess.DEVNULL,
                       timeout=20,check=True)
        raw = file.read_bytes()
    if len(raw) != 16 + 48*args.count:
        raise RuntimeError("fixture size")
    channel = Channel(exe)
    rclpy.init(args=[])
    node = rclpy.create_node(f"rove_{os.environ['ROS_DISTRO']}_bridge",enable_rosout=False,
                             start_parameter_services=False)
    sent = received = services = 0
    try:
        def accept(message):
            nonlocal received
            fields = {"header":{"frame_id":message.header.frame_id,
                                "stamp":{"sec":message.header.stamp.sec,
                                         "nanosec":message.header.stamp.nanosec}},
                      "temperature":message.temperature,"variance":message.variance}
            # The isolated peer's clock is a known sequence oracle for this test.
            # No general ROS Header sequence is inferred from time.
            seq = received + 1
            if (fields["header"]["stamp"] != {"sec":seq,"nanosec":250000000} or
                    message.temperature != 18.0 + (seq*7 % 60)/8 or message.variance != 0.0):
                raise RuntimeError("reverse data, order or loss")
            wire = from_ros(fields,2,sequence=seq)
            expect(channel.send(wire),wire)
            received += 1

        def health(request,response):
            nonlocal services
            if request.get_fields_and_field_types():
                raise RuntimeError("nonempty health request")
            corr = services+1
            ping = trigger_request({},corr)
            value = trigger_result(channel.send(ping),corr)
            response.success = value["success"]
            response.message = value["message"]
            services += 1
            return response

        output = node.create_publisher(Temperature,"/rove_lab/out",qos_profile_sensor_data)
        incoming = node.create_subscription(Temperature,"/rove_lab/in",accept,qos_profile_sensor_data)
        # Humble lacks the per-subscription method. Graph discovery only
        # gates startup on this isolated topic. Require every actual reply.
        if os.environ["ROS_DISTRO"] == "humble":
            def publishers():
                return node.count_publishers("/rove_lab/in")
        else:
            publishers = incoming.get_publisher_count
        node.create_service(Trigger,"/rove_lab/health",health)
        end = time.monotonic()+args.count/10+55
        due = None
        started = None
        while time.monotonic() < end:
            rclpy.spin_once(node,timeout_sec=0.005)
            now = time.monotonic()
            if due is None and output.get_subscription_count() and publishers():
                started = due = now+0.6
            if due is not None and sent < args.count and now >= due:
                off = 16+48*sent
                fields = to_ros(raw[off:off+48],2)
                msg = Temperature()
                stamp = fields["header"]["stamp"]
                msg.header.stamp.sec = stamp["sec"]
                msg.header.stamp.nanosec = stamp["nanosec"]
                msg.header.frame_id = fields["header"]["frame_id"]
                msg.temperature = fields["temperature"]
                msg.variance = fields["variance"]
                output.publish(msg)
                sent += 1
                due = max(started+sent*0.1, now+0.05)
            if sent == received == args.count and services == args.count//10:
                break
        else:
            raise RuntimeError(("bridge deadline",sent,received,services))
        # Allow the final service response to leave the middleware before teardown.
        grace = time.monotonic()+0.5
        while time.monotonic() < grace:
            rclpy.spin_once(node,timeout_sec=0.02)
        report = channel.close()
        if report["delivered"] != args.count or report["retries"] or received != args.count:
            raise RuntimeError("private endpoint mismatch")
        print(json.dumps({"bridge":os.environ["ROS_DISTRO"].capitalize(),"sent":sent,"received":received,
                          "acks":report["delivered"],"health":services,
                          "elapsed_s":round(time.monotonic()-started,3)}),flush=True)
    finally:
        if not channel.done.is_set():
            channel.close(abort=True)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
