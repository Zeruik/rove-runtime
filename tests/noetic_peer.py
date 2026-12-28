# SPDX-License-Identifier: MIT
"""One synthetic Noetic exchange in the isolated CI lab, Python 3.8."""
import json
from pathlib import Path
import queue
import select
import signal
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from noetic_lab import require_isolation

require_isolation()

import rospy
from sensor_msgs.msg import Temperature
from std_srvs.srv import Empty, EmptyResponse, Trigger


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def reply(seconds, value):
    msg = Temperature()
    msg.header.frame_id = "lab_probe"
    msg.header.stamp = rospy.Time(seconds, 250000000)
    msg.temperature = value
    msg.variance = 0.0
    # The publisher assigns header.seq, including the deliberate stale reply.
    return msg


def check_cut():
    # Only the bridge owning this child can release the barrier. No services
    # are polled while the last publication is still crossing the queue.
    ready, _, _ = select.select([sys.stdin.buffer], [], [], 5)
    check(ready and sys.stdin.buffer.read(1) == b"!", "cut_barrier")
    health = rospy.ServiceProxy("/rove_lab/health", Trigger)()
    check(not health.success and health.message == "unavailable", "false_health")
    try:
        rospy.ServiceProxy("/rove_lab/ping", Empty)()
    except rospy.ServiceException as exc:
        check("service cannot process request: unavailable" in str(exc),
              "unexpected_empty_transport_failure")
    else:
        raise RuntimeError("false_empty_success")


def exchange(epoch, cut=False):
    inbox = queue.Queue(maxsize=12)
    overflow = threading.Event()

    def enqueue(msg):
        try:
            inbox.put_nowait(msg)
        except queue.Full:
            overflow.set()

    rospy.init_node("rove_peer_" + str(epoch), disable_rosout=True)
    sub = rospy.Subscriber("/rove_lab/out", Temperature, enqueue, queue_size=12)
    pub = rospy.Publisher("/rove_lab/in", Temperature, queue_size=12, latch=False)
    try:
        deadline = time.monotonic() + 15
        while not (sub.get_num_connections() and pub.get_num_connections()):
            check(not rospy.is_shutdown() and time.monotonic() < deadline, "connection_timeout")
            time.sleep(0.02)
        check(sub.get_num_connections() == pub.get_num_connections() == 1, "unexpected_peer")

        rospy.wait_for_service("/rove_lab/health", timeout=5)
        health = rospy.ServiceProxy("/rove_lab/health", Trigger)()
        check(health.success and health.message == "active", "bad_health")
        rospy.wait_for_service("/rove_lab/ping", timeout=5)
        pong = rospy.ServiceProxy("/rove_lab/ping", Empty)()
        check(isinstance(pong, EmptyResponse) and not pong.__slots__, "bad_ping")

        count = 6 if cut else 10
        for i in range(1, count + 1):
            try:
                msg = inbox.get(timeout=5)
            except queue.Empty:
                raise RuntimeError("sample_timeout") from None
            check(not overflow.is_set() and not rospy.is_shutdown(), "interrupted")
            seq = (epoch - 1) * 10 + i
            h = msg.header
            check(h.seq == seq and h.frame_id == "lab_probe" and
                  h.stamp.secs == seq and h.stamp.nsecs == 0 and
                  msg.temperature == 20 + (seq - 1) / 5 and msg.variance == 0.04,
                  "sample_mismatch_" + str(seq))
            if epoch == 2 and i == 1:
                pub.publish(reply(110, 19.25))
            pub.publish(reply(100 * epoch + i, 18 + i / 8))
        if cut:
            check_cut()
        time.sleep(0.4)
        check(not rospy.is_shutdown(), "early_shutdown")
    finally:
        sub.unregister()
        pub.unregister()
    check(not overflow.is_set() and inbox.empty(), "unexpected_extra_sample")
    result = dict(epoch=epoch, received=count, replies=count, stale_sent=int(epoch == 2),
                  health="active", ping=True)
    if cut:
        result.update(cut_at=16, after_health="unavailable", after_ping="unavailable")
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    cut = sys.argv[1:] == ["2", "--cut"]
    if not cut and sys.argv[1:] not in (["1"], ["2"]):
        raise SystemExit("usage: noetic_peer.py 1 | 2 [--cut]")
    # Linux wall-time backstop also bounds node registration and synchronous RPC.
    signal.alarm(45)
    try:
        exchange(int(sys.argv[1]), cut)
    except Exception as exc:
        reason = str(exc) if type(exc) is RuntimeError else type(exc).__name__
        raise SystemExit("Noetic peer failed: " + reason) from None
