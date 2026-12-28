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


class MaskedAckChannel(Channel):
    """Test-only fault between the real child's response and the bridge."""
    masked = False

    def send(self, request):
        reply = super().send(request)
        if request == frame(1, 6, 206250000000, 18.75, 0):
            expect(reply, request)
            check(not self.masked, "repeated ambiguous request")
            self.masked = True
            raise BrokenPipeError("simulated missing acknowledgement")
        return reply


class Session:
    """Serialize all calls. Recover only a known pre-write exit, once per epoch."""
    def __init__(self, exe=None):
        self.exe = exe
        self.channel = None
        self.lock = threading.Lock()
        self.calls = []
        self.last_ns = 0
        self.bound = []
        self.stopped = None
        self.resumed = None

    def start(self, channel_type=Channel):
        with self.lock:
            check(self.channel is None and self.stopped is None, "session not clean")
            self.channel = channel_type(self.exe)
            self.calls.clear()
            self.bound.clear()
            self.resumed = None

    def health(self, kind):
        with self.lock:
            check(self.channel is not None and self.stopped is None, "offline")
            request_id = len(self.calls) + 1
            try:
                reply = self.channel.send(trigger_request({}, request_id))
                response = trigger_result(reply, request_id)
            except (OSError, ValueError, RuntimeError):
                self.stopped = dict(status="service_unconfirmed", kind=kind)
                raise
            self.calls.append(kind)
            return response

    def _ensure_live(self, key):
        if self.exe is None or self.channel.process.poll() is None:
            return
        # No byte of this request has been handed to send(). Never reconnect
        # from inside the send/ACK failure path.
        self.stopped = dict(status="not_sent", sample=key)
        if self.resumed is not None:
            raise BrokenPipeError("replacement budget exhausted")
        previous, self.channel = self.channel, None
        previous.close(abort=True)
        last = len(self.bound)
        stamp = self.last_ns if last else 0
        self.resumed = dict(last_confirmed=last, stamp_ns=stamp, pending=key)
        self.channel = Channel(self.exe, last=last, stamp=stamp)
        probe = frame(3, 1)
        expect(self.channel.send(probe), probe)
        self.stopped = None

    def accept(self, epoch, m):
        with self.lock:
            check(self.channel is not None and self.stopped is None, "offline")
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
            key = (epoch, source, i, stamp)
            self._ensure_live(key)
            # Mark before dispatch so interruption or invalid ACK fails closed.
            self.stopped = dict(status="unconfirmed", sample=key)
            expect(self.channel.send(payload), payload)
            self.bound.append(key)
            self.last_ns = stamp
            self.stopped = None
            return True


REGISTRATIONS = (("/rove_lab/out",), ("/rove_lab/in",),
                 ("/rove_lab/health", "/rove_lab/ping"))


def registration_state(master, owner):
    """Inspect only the fixed lab routes. Never overwrite an unexpected owner."""
    groups = master.getSystemState()
    check(len(groups) == 3, "unexpected master state")
    found = []
    for entries, wanted in zip(groups, REGISTRATIONS):
        routes = dict(entries)
        for name in wanted:
            owners = routes.get(name, [])
            check(owners in ([], [owner]), "foreign registration")
            found.append(bool(owners))
    return tuple(found)


def rebind(master, owner, uri, services):
    # No live callers or in-flight deliveries at this boundary. A partial
    # registration is terminal for the lab and never enables a second session.
    check(registration_state(master, owner) == (False,)*4, "registry not empty")
    check(not master.registerPublisher("/rove_lab/out", "sensor_msgs/Temperature", uri),
          "unexpected subscribers")
    check(not master.registerSubscriber("/rove_lab/in", "sensor_msgs/Temperature", uri),
          "unexpected publishers")
    for name, endpoint in zip(REGISTRATIONS[2], services):
        master.registerService(name, endpoint, uri)
    check(registration_state(master, owner) == (True,)*4 and master.lookupNode(owner) == uri
          and tuple(master.lookupService(s) for s in REGISTRATIONS[2]) == services,
          "incomplete recovery")


class LabMaster:
    """Own only the isolated test Master child. No host process discovery."""
    def __init__(self):
        self.child = None

    def start(self, client):
        self.child = subprocess.Popen([sys.executable, "-s", "-B", __file__, "--master"])

        def ready():
            check(self.child.poll() is None, "master exited")
            try:
                return client.getPid() == self.child.pid
            except OSError:
                return False

        wait_until(ready)

    def stop(self):
        if self.child is not None and self.child.poll() is None:
            self.child.kill()
            self.child.wait(timeout=5)

    def replace(self, client, owner):
        check(registration_state(client, owner) == (True,)*4, "missing original registration")
        uri = client.lookupNode(owner)
        services = tuple(client.lookupService(s) for s in REGISTRATIONS[2])
        self.stop()
        check(self.child.returncode == -9, "master fault not injected")
        try:
            client.getPid()
        except ConnectionRefusedError:
            pass
        else:
            raise RuntimeError("master still reachable")
        self.start(client)
        check(registration_state(client, owner) == (False,)*4, "expected lost registrations")
        rebind(client, owner, uri, services)
        print(json.dumps(dict(master_restart=True, outage_confirmed=True,
                              registered_before=4, after_restart=0, recovered=4)), flush=True)


def master_child():
    require_isolation()
    import signal
    from rosmaster.master import Master
    master = Master(11311)
    master.start()
    signal.pause()


def run(interrupt=False):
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
    from rosgraph.masterapi import Master
    from sensor_msgs.msg import Temperature
    from std_srvs.srv import Empty, EmptyResponse, Trigger, TriggerResponse

    exe = ROOT / "rove-runtime"
    samples = fixture(exe)
    master = LabMaster()
    registry = Master("/rove_noetic_lab")
    state = Session(exe)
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

    try:
        master.start(registry)
        rospy.init_node("rove_noetic_lab", disable_rosout=True)
        pub = rospy.Publisher("/rove_lab/out", Temperature, queue_size=2, latch=False)
        sub = rospy.Subscriber("/rove_lab/in", Temperature, receive, queue_size=4)
        health = rospy.Service("/rove_lab/health", Trigger, trigger)
        empty = rospy.Service("/rove_lab/ping", Empty, ping)
        print("Noetic definitions", Temperature._md5sum, Trigger._md5sum, Empty._md5sum)
        for epoch in (1, 2):
            if epoch == 2:
                check(state.channel is None and not messages.qsize(), "busy recovery boundary")
                master.replace(registry, rospy.get_name())
                check(messages.empty() and not overflow.is_set(), "late delivery")

            cut = interrupt and epoch == 2
            count = 6 if cut else 10
            state.start(MaskedAckChannel if cut else Channel)
            peer = subprocess.Popen([sys.executable, "-s", "-B", ROOT / "tests/noetic_peer.py",
                                     str(epoch)] + (["--cut"] if cut else []),
                                    stdin=subprocess.PIPE if cut else subprocess.DEVNULL)
            try:
                wait_until(lambda: pub.get_num_connections() == sub.get_num_connections() == 1
                           and sorted(state.calls) == ["empty", "trigger"])
                stale = 0
                for i in range(1, count+1):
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
                        if interrupt and epoch == 1 and i == 5:
                            # Fault injector only. The receiver must notice the
                            # dead child on its own before handing it the frame.
                            state.channel.process.kill()
                            state.channel.process.wait(timeout=5)
                        try:
                            accepted = state.accept(epoch, incoming)
                        except BrokenPipeError:
                            check(cut and i == count and state.channel.masked and
                                  state.stopped == dict(status="unconfirmed",
                                                        sample=(2, 7, 6, 206250000000)),
                                  "unexpected pipe failure")
                            peer.stdin.write(b"!")
                            peer.stdin.flush()
                            break
                        if accepted:
                            break
                        stale += 1
                        check(epoch == 2 and i == stale == h.seq == 1 and
                              from_ros(incoming, 1) == frame(1, 1, 110250000000, 19.25, 0),
                              "unexpected stale input")
                check(peer.wait(timeout=10) == 0 and stale == epoch-1, "peer failure")
            finally:
                if peer.stdin is not None:
                    peer.stdin.close()
                if peer.poll() is None:
                    peer.kill()
                    peer.wait()
            wait_until(lambda: not pub.get_num_connections() and not sub.get_num_connections())
            check(messages.empty() and not overflow.is_set(), "unexpected pending data")
            with state.lock:
                channel, state.channel = state.channel, None
                check(sorted(state.calls) == ["empty", "trigger"], "service count")
            report = channel.close()
            resumed = interrupt and epoch == 1
            if resumed:
                check(state.resumed == dict(last_confirmed=4, stamp_ns=104250000000,
                                            pending=(1, 5, 5, 105250000000)), "resume cursor")
            else:
                check(state.resumed is None, "unexpected reconnect")
            check(report["delivered"] == (6 if resumed else count) and report["last"] == count
                  and not report["retries"] and len(state.bound) == count-int(cut)
                  and bool(state.stopped) == cut, "worker accounting")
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
            print(json.dumps(dict(epoch=epoch, peer_departed=True, sent=count, stale=stale,
                                  confirmed=len(state.bound), stop=state.stopped, resume=state.resumed,
                                  unsent_outbound=[17, 18, 19, 20] if cut else [],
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
    if sys.argv[1:] == ["--master"]:
        master_child()
    elif sys.argv[1:] == ["--interrupt"]:
        run(interrupt=True)
    elif len(sys.argv) == 1:
        run()
    else:
        raise SystemExit("unexpected arguments")
