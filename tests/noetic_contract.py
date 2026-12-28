# SPDX-License-Identifier: MIT
"""No ROS imports. Offline mapping, disconnect and private worker checks."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "adapters"))
from noetic_lab import MaskedAckChannel, rebind, Session, fixture, check, require_isolation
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


def interrupted(exe):
    def sample(epoch, i):
        return to_ros(frame(1, i+epoch-1, (100*epoch+i)*10**9+250000000, 18+i/8, 0), 1)

    live = Session(exe)
    live.start()
    try:
        for i in range(1, 5):
            check(live.accept(1, sample(1, i)), "initial ACK")
        for i in (5, 6):
            live.channel.process.kill()
            live.channel.process.wait(timeout=5)
            if i == 5:
                check(live.accept(1, sample(1, i)) and live.resumed["last_confirmed"] == 4,
                      "failed pre-write recovery")
            else:
                refuse(lambda: live.accept(1, sample(1, i)), BrokenPipeError)
                check(live.stopped["status"] == "not_sent" and len(live.bound) == 5, "budget")
                refuse(lambda: live.accept(1, sample(1, i)), RuntimeError)
    finally:
        if live.channel:
            live.channel.close(abort=True)

    uncertain = Session(exe)
    uncertain.start(MaskedAckChannel)
    try:
        for i in range(1, 6):
            check(uncertain.accept(2, sample(2, i)), "initial ACK")
        refuse(lambda: uncertain.accept(2, sample(2, 6)), BrokenPipeError)
        check(len(uncertain.bound) == 5 and uncertain.stopped["status"] == "unconfirmed"
              and uncertain.last_ns == 205250000000 and uncertain.resumed is None, "ACK loss")
        refuse(lambda: uncertain.accept(2, sample(2, 6)), RuntimeError)
        refuse(lambda: uncertain.accept(2, sample(2, 7)), RuntimeError)
        refuse(lambda: uncertain.health("empty"), RuntimeError)
        report = uncertain.channel.close()
        check(report["delivered"] == 6 and report["retries"] == 0, "ambiguous replay")
    finally:
        if not uncertain.channel.done.is_set():
            uncertain.channel.close(abort=True)
    print("confirmed pre-write resume, exhausted budget and no ambiguous retry")


def main(exe):
    interrupted(exe)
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
