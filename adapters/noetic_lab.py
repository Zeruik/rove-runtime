# SPDX-License-Identifier: MIT
"""Fixed offline-container Noetic experiment. No general routing or device support."""
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from link import Channel, expect, frame
from ros_fields import from_ros, to_ros, trigger_request, trigger_result


def require_isolation():
    if (sys.platform != "linux" or os.geteuid() != 65534 or ROOT != Path("/lab")
            or set(os.listdir("/sys/class/net")) != {"lo"}
            or os.environ.get("ROS_MASTER_URI") != "http://127.0.0.1:11311"
            or os.environ.get("ROS_LOG_DIR") != "/tmp/log"
            or os.environ.get("ROS_IP") != "127.0.0.1" or os.environ.get("ROS_HOSTNAME")
            or os.environ.get("ROS_DISTRO") != "noetic" or os.environ.get("ROS_VERSION") != "1"
            or not os.statvfs("/").f_flag & os.ST_RDONLY
            or not os.statvfs(ROOT).f_flag & os.ST_RDONLY):
        raise SystemExit("requires the isolated Noetic CI lab")


def check(ok, name):
    if not ok:
        raise RuntimeError(name)


def wait_until(condition, seconds=12):
    deadline = time.monotonic() + seconds
    while not condition():
        check(time.monotonic() < deadline, "discovery deadline")
        time.sleep(0.05)


def fixture(exe):
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "room.rvr"
        subprocess.run([exe, "demo", "--count", "20", "--period-ms", "1000",
                        "--record", path, "--json"], timeout=10, check=True,
                       stdout=subprocess.DEVNULL)
        raw = path.read_bytes()
    check(len(raw) == 16 + 48*20 and raw[:4] == b"RVR1", "recording")
    return [to_ros(raw[i:i+48], 1) for i in range(16, len(raw), 48)]


class Session:
    """One in-flight request per native worker. Commit only on a matching ACK."""
    def __init__(self):
        self.channel = None
        self.lock = threading.Lock()
        self.calls = []
        self.last_ns = 0
        self.bound = []

    def health(self, kind):
        with self.lock:
            check(self.channel is not None, "offline")
            request_id = len(self.calls) + 1
            response = trigger_result(self.channel.send(trigger_request({}, request_id)), request_id)
            self.calls.append(kind)
            return response

    def accept(self, epoch, m):
        with self.lock:
            check(self.channel is not None, "offline")
            # Preserve the native ROS wire sequence separately from the local cursor.
            native = from_ros(m, 1)
            h = m["header"]
            source = h["seq"]
            stamp = h["stamp"]["secs"]*10**9 + h["stamp"]["nsecs"]
            if stamp <= self.last_ns:
                return False
            i = len(self.bound) + 1
            check(source == i + epoch - 1 and stamp == (100*epoch+i)*10**9 + 250000000
                  and native == frame(1, source, stamp, 18+i/8, 0), "source mismatch")
            payload = frame(1, i, stamp, m["temperature"], m["variance"])
            expect(self.channel.send(payload), payload)
            self.bound.append((epoch, source, i, stamp))
            self.last_ns = stamp
            return True


def run():
    require_isolation()
    import hashlib
    from xml.etree import ElementTree
    share = Path("/opt/ros/noetic/share")
    for name in ("rosmaster", "rospy", "std_msgs", "sensor_msgs", "std_srvs"):
        pkg = ElementTree.parse(share / name / "package.xml")
        print(name, pkg.findtext("version"), [x.text for x in pkg.findall("license")])
    for name in ("sensor_msgs/msg/Temperature.msg", "std_msgs/msg/Header.msg",
                 "std_srvs/srv/Trigger.srv", "std_srvs/srv/Empty.srv"):
        print(name, hashlib.sha256((share / name).read_bytes()).hexdigest())
    Path(os.environ["ROS_LOG_DIR"]).mkdir(mode=0o700, exist_ok=True)
    import rospy
    from rosmaster.master import Master
    from sensor_msgs.msg import Temperature
    from std_srvs.srv import Empty, EmptyResponse, Trigger, TriggerResponse

    exe = ROOT / "rove-runtime"
    samples = fixture(exe)
    master = Master(11311)
    state = Session()
    messages = queue.Queue(maxsize=4)
    overflow = threading.Event()

    def receive(message):
        try:
            messages.put_nowait(message)
        except queue.Full:
            overflow.set()

    def trigger(_):
        try:
            return TriggerResponse(**state.health("trigger"))
        except Exception:
            return TriggerResponse(False, "unavailable")

    def ping(_):
        try:
            response = state.health("empty")
            check(response == {"success": True, "message": "active"}, "empty health")
        except Exception:
            raise rospy.ServiceException("unavailable") from None
        return EmptyResponse()

    master.start()
    try:
        rospy.init_node("rove_noetic_lab", disable_rosout=True)
        pub = rospy.Publisher("/rove_lab/out", Temperature, queue_size=2, latch=False)
        sub = rospy.Subscriber("/rove_lab/in", Temperature, receive, queue_size=4)
        health = rospy.Service("/rove_lab/health", Trigger, trigger)
        empty = rospy.Service("/rove_lab/ping", Empty, ping)
        print("Noetic definitions", Temperature._md5sum, Trigger._md5sum, Empty._md5sum)
        for epoch in (1, 2):
            with state.lock:
                state.calls.clear()
                state.bound.clear()
                state.channel = Channel(exe)
            peer = subprocess.Popen([sys.executable, "-s", "-B", ROOT / "tests/noetic_peer.py",
                                     str(epoch)])
            try:
                wait_until(lambda: pub.get_num_connections() == sub.get_num_connections() == 1
                           and sorted(state.calls) == ["empty", "trigger"])
                stale = 0
                for i in range(1, 11):
                    row = samples[(epoch-1)*10 + i-1]
                    msg = Temperature()
                    msg.header.frame_id = row["header"]["frame_id"]
                    msg.header.stamp = rospy.Time(**row["header"]["stamp"])
                    msg.temperature, msg.variance = row["temperature"], row["variance"]
                    pub.publish(msg)
                    check(msg.header.seq == row["header"]["seq"], "publisher rewrote sequence")
                    while True:
                        m = messages.get(timeout=5)
                        h = m.header
                        incoming = dict(header=dict(seq=h.seq, frame_id=h.frame_id,
                                        stamp=dict(secs=h.stamp.secs, nsecs=h.stamp.nsecs)),
                                        temperature=m.temperature, variance=m.variance)
                        if state.accept(epoch, incoming):
                            break
                        stale += 1
                        check(epoch == 2 and i == stale == h.seq == 1 and
                              from_ros(incoming, 1) == frame(1, 1, 110250000000, 19.25, 0),
                              "unexpected stale input")
                check(peer.wait(timeout=10) == 0 and stale == epoch-1, "peer failure")
            finally:
                if peer.poll() is None:
                    peer.kill()
                    peer.wait()
            wait_until(lambda: not pub.get_num_connections() and not sub.get_num_connections())
            check(messages.empty() and not overflow.is_set(), "unexpected pending data")
            with state.lock:
                channel, state.channel = state.channel, None
                check(sorted(state.calls) == ["empty", "trigger"], "service count")
            report = channel.close()
            check(report["delivered"] == report["last"] == 10 and not report["retries"], "worker")
            # A deliberately unavailable worker must never fabricate a healthy reply.
            failure = rospy.ServiceProxy("/rove_lab/health", Trigger)()
            check(not failure.success and failure.message == "unavailable", "false health")
            try:
                rospy.ServiceProxy("/rove_lab/ping", Empty)()
            except rospy.ServiceException as exc:
                check("service cannot process request: unavailable" in str(exc),
                      "unexpected Empty transport failure")
            else:
                raise RuntimeError("false empty success")
            print(json.dumps(dict(epoch=epoch, peer_departed=True, sent=10, stale=stale,
                                  source_to_local=state.bound, worker=report,
                                  health=1, empty=1, offline_denials=2, empty_refusal="unavailable")), flush=True)
        health.shutdown()
        empty.shutdown()
    finally:
        if state.channel is not None:
            state.channel.close(abort=True)
        rospy.signal_shutdown("lab finished")
        master.stop()


if __name__ == "__main__":
    run()
