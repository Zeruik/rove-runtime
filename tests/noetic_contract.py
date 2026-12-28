# SPDX-License-Identifier: MIT
"""No ROS imports. Offline mapping, disconnect and private worker checks."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from noetic_lab import rebind, Session, fixture, check, require_isolation
from link import Channel, frame
from ros_fields import to_ros, from_ros


def refuse(action, error):
    try:
        action()
    except error:
        return
    raise RuntimeError("expected refusal")


def registry_faults():
    owner = "/rove_noetic_lab"
    services = ("health-uri", "ping-uri")

    class Registry:
        def __init__(self):
            self.groups = [[], [], []]
            self.uris = {}

        def getSystemState(self):
            return self.groups

        def registerPublisher(self, name, kind, uri):
            self.groups[0].append((name, [owner]))
            return []

        def registerSubscriber(self, name, kind, uri):
            self.groups[1].append((name, [owner]))
            return []

        def registerService(self, name, endpoint, uri):
            self.groups[2].append((name, [owner]))
            self.uris[name] = endpoint

        def lookupService(self, name):
            return self.uris[name]

        def lookupNode(self, name):
            return "node-uri"

    def recover(r):
        rebind(r, owner, "node-uri", services)

    foreign = Registry()
    foreign.groups[2].append(("/rove_lab/ping", ["/other"]))
    refuse(lambda: recover(foreign), RuntimeError)
    check(not foreign.groups[0], "mutated foreign graph")
    incomplete = Registry()
    incomplete.registerService = lambda *args: None
    refuse(lambda: recover(incomplete), RuntimeError)
    refuse(lambda: recover(incomplete), RuntimeError)
    wrong = Registry()
    wrong.lookupService = lambda name: "wrong"
    refuse(lambda: recover(wrong), RuntimeError)
    wrong_node = Registry()
    wrong_node.lookupNode = lambda name: "replaced"
    refuse(lambda: recover(wrong_node), RuntimeError)
    occupied = Registry()
    occupied.registerPublisher = lambda *args: ["unexpected-subscriber"]
    refuse(lambda: recover(occupied), RuntimeError)
    check(not occupied.uris, "services exposed during conflict")
    good = Registry()
    recover(good)
    refuse(lambda: recover(good), RuntimeError)
    print("offline registry ownership, partial recovery and endpoint mismatch passed")


def main(exe):
    registry_faults()
    refuse(require_isolation, SystemExit)
    check(len(fixture(exe)) == 20, "fixture")
    top = frame(1, 2**32-1, (2**32)*10**9-1, 20, 0)
    check(from_ros(to_ros(top, 1), 1) == top, "uint32 max")
    refuse(lambda: to_ros(top, 2), ValueError)
    refuse(lambda: to_ros(frame(1, 2**32), 1), ValueError)
    refuse(lambda: to_ros(frame(1, 1, 2**32*10**9), 1), ValueError)
    state = Session()
    first = to_ros(frame(1, 1, 101250000000, 18.125, 0), 1)
    refuse(lambda: state.accept(1, first), RuntimeError)
    state.channel = Channel(exe)
    try:
        bad = to_ros(frame(1, 2, 101250000000, 18.125, 0), 1)
        refuse(lambda: state.accept(1, bad), RuntimeError)
        check(not state.bound and state.last_ns == 0, "invalid cursor advance")
        check(state.accept(1, first) and not state.accept(1, first), "duplicate")
        check(not state.accept(1, to_ros(frame(1, 2, 1), 1)), "rollback")
        state.channel.process.kill()
        state.channel.process.wait(timeout=5)
        second = to_ros(frame(1, 2, 102250000000, 18.25, 0), 1)
        refuse(lambda: state.accept(1, second), OSError)
        check(state.bound == [(1, 1, 1, 101250000000)], "unconfirmed delivery")
    finally:
        state.channel.close(abort=True)
        state.channel = None
    refuse(lambda: state.health("empty"), RuntimeError)
    print("offline Noetic field bounds, order and worker loss passed")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
