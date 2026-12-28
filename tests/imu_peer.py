# SPDX-License-Identifier: MIT
"""Independent Python Jazzy peer for the network-disabled lab."""
import os
import subprocess
import sys
import time

if (sys.platform != "linux" or os.geteuid() == 0 or set(os.listdir("/sys/class/net")) != {"lo"}
        or os.environ.get("ROS_DOMAIN_ID") != "47" or os.environ.get("ROS_DISTRO") != "jazzy"
        or os.environ.get("RMW_IMPLEMENTATION") != "rmw_fastrtps_cpp"
        or os.environ.get("ROS_AUTOMATIC_DISCOVERY_RANGE") != "LOCALHOST"
        or os.environ.get("ROS_STATIC_PEERS")):
    raise SystemExit("isolated Jazzy lab required")

import rclpy
from sensor_msgs.msg import Imu


def sample(n, peer):
    msg = Imu()
    msg.header.frame_id = "peer_imu" if peer else "bench_imu"
    ns = 7993000456 + n*9000000 if peer else 2997000123 + n*4000000
    msg.header.stamp.sec, msg.header.stamp.nanosec = divmod(ns, 10**9)
    msg.orientation.w = 0.0  # ROS Quaternion defaults to identity, unavailable uses all zeros.
    fields = ("orientation", "angular_velocity", "linear_acceleration")
    vectors = ((-0.4, 0.4, 0.8, 0.2), (-n/2048, n/256, -0.125), (-0.125, n/64, 9.875)) if peer else (
        (0.2, 0.4, -0.4, 0.8), (n/1024, -n/512, 0.03125), (0.375, -n/128, 9.75))
    for i, field in enumerate(fields):
        phase = (n+i+2*int(peer)) % 5
        cov = getattr(msg, field+"_covariance")
        if phase == 1:
            cov[0] = -1.0
            continue
        for axis, value in zip("xyzw", vectors[i]):
            setattr(getattr(msg, field), axis, value)
        if phase:
            for j, value in enumerate((4, 1, -1, 1, 5, 2, -1, 2, 9)):
                cov[j] = value*(i+1)/(2048 if peer else 4096)
    return msg


rclpy.init(args=[])
node = rclpy.create_node("imu_oracle")
writer = node.create_publisher(Imu, "/rove_lab/imu/in", 10)
count = 0


def receive(msg):
    global count
    count += 1
    if count > 1000 or msg != sample(count, False):
        expected = sample(count, False)
        diff = [k for k in msg.get_fields_and_field_types() if getattr(msg, k) != getattr(expected, k)]
        raise ValueError(("outbound IMU mismatch", count, diff))
    if restarting and count == 3:
        for delta in (2000000, -8000000, -18000000):
            bad = sample(4, True)
            stamp = bad.header.stamp
            ns = stamp.sec*10**9 + stamp.nanosec + delta
            stamp.sec, stamp.nanosec = divmod(ns, 10**9)
            writer.publish(bad)
    capture = count + int(restarting and count >= 3)
    writer.publish(sample(capture, True))


reader = node.create_subscription(Imu, "/rove_lab/imu/out", receive, 10)
for restarting in (False, True):
    count = 0
    limit = 4 if restarting else 1000
    args = [sys.argv[1]] + (["--restart"] if restarting else [])
    with subprocess.Popen(args) as process:
        try:
            deadline = time.monotonic()+85
            while process.poll() is None and time.monotonic() < deadline:
                rclpy.spin_once(node, timeout_sec=0.1)
            if process.poll() != 0 or count != limit:
                raise RuntimeError(("IMU exchange incomplete", count, process.poll()))
        finally:
            if process.poll() is None:
                process.kill()
    deadline = time.monotonic()+8
    while reader.get_publisher_count() or writer.get_subscription_count():
        if time.monotonic() >= deadline:
            raise RuntimeError("previous IMU endpoints still discovered")
        rclpy.spin_once(node, timeout_sec=0.05)
    if count != limit:
        raise RuntimeError("unexpected trailing IMU")
    print("peer observed endpoint departure", count, flush=True)
node.destroy_node()
rclpy.shutdown()
print("Jazzy Imu independent peer validated 1000 per direction and restart")
