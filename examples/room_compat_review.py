# SPDX-License-Identifier: MIT
"""Room compatibility review v1. Fixed recorded inputs only, no ROS dependency."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys

PIN = "7f15ca0f24665f809b47d537c37a7aeb84225b99daae2689fb57b5d2c0bdd2ac"
SHA = "55c64820f1dd6f7847c05b9a74ecd52a9abe9854"
KINDS = ("RNX1", "GetParameters", "ParameterEvent", "EventOrigin", "RoomAtomic",
         "RoomLifecycle", "RoomBinding", "RoomQoS", "RoomSpan")
DISTROS = ("noetic", "humble", "jazzy")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def load(raw):
    require(sha256(raw).hexdigest() == PIN, "changed evidence")
    rows = {}
    for row in map(json.loads, raw.splitlines()):
        key = row["distro"], row["kind"]
        require(key not in rows and row["revision"] == SHA and
                row["run"] == 52485097177 and row["job"] == 162368996970, "provenance")
        rows[key] = row
    return rows


def verify(rows):
    require(set(rows) == {(d, k) for d in DISTROS for k in KINDS
                          if d != "noetic" or k == "RNX1"}, "coverage")
    for d in DISTROS:
        echo = rows[d, "RNX1"]
        require(echo["forward"] == echo["returned"] == [6, 3] and
                echo["unknownVisibility"] == 9 and echo["shaFilesUnchanged"] == 8
                and echo["retry"] is False, "echo")
        if d == "noetic":
            continue
        query, event, origin, atomic, life, binding, qos, span = (rows[d, k] for k in KINDS[1:])
        require(all(r["retry"] is False for r in
                    (query, event, origin["optional"], atomic, life, binding, qos, span)), "retry")
        require(query["scope"] == "closed_history" and query["callbacks"] == 3
                and query["clientResults"] == 2 and query["timedOut"] == "unknown"
                and query["localCancelled"] and query["serverContinued"], "query")
        require(len(event["received"]) == 4 and event["uniquePayloads"] == 2
                and event["current"] is False and event["sessionFromMessage"] == "unknown"
                and origin["optional"]["receiptSession"] == "unknown"
                and origin["combinedBytes"] - origin["ordinaryBytes"] == 439, "origin")
        require(atomic["replies"] == ["rejected", "accepted", "unknown"]
                and atomic["readbackAndCounts"] == [[[8, 1], [5, 5]], [[8, 1], [5, 5]],
                                                    [[9, 2], [3, 3]], [[1, 1], [0, 0]]]
                and atomic["unchanged"], "atomic")
        require(len({r["archive"] for r in (atomic, life, binding, qos, span)}) == 1
                and life["unchanged"] and span["unchanged"], "archive")
        states = life["trace"]
        trace = binding["trace"]
        require(len(states) == 14 and sum(s[1] is True for s in states) == 9
                and sum(s[1] is False for s in states) == 4
                and binding["sourceState"] == "closed" and binding["current"] is False
                and binding["sdkRevision"] == 12 and binding["head"] == 2
                and binding["processing"] == "unknown", "lifecycle")
        require(Counter(t[4] for t in trace) ==
                dict(history=3, unavailable=13, mismatch=6, unknown=4), "decisions")
        for step, generation, name, state, decision, count in trace:
            if name == "selected":
                require(states[step][3] == state and (states[step][5] or 0) == count, "state")
            if decision == "history":
                require(name == "selected" and state == "active" and count == 12
                        and (step, generation) in ((4, 1), (5, 1), (10, 2)), "binding")
            else:
                require(count == 0, "withheld")
        require(qos["age"] == span["age"] and qos["age"]["expired_at_join"] == [[1,2,3,4]]*2
                and qos["age"]["sim_join_ns"] == 81000000, "application clock")
        for lane, ids in (("v3", []), ("mixed", []), ("t1", [5]), ("t3", [3,4,5])):
            require(qos["before"][lane] == [ids]*2 and
                    qos["cumulative"][lane] == [ids+[6]]*2, "depth")
        require(span["span_ns"] == {"short":500000000, "long":60000000000}
                and span["exit_observed_ns"] < span["join_ns"]
                and span["processing"] == "unknown", "clock")
        for begin, end in span["publish_ns"].values():
            require(span["join_ns"] - end > 500000000 and
                    span["end_ns"] - begin < 60000000000, "lifespan window")
        for role in ("live", "ended"):
            for length in ("short", "long"):
                for field in ("temperature", "relative_humidity"):
                    key = "_".join((role, length, field))
                    ids = [seq for seq, _ in span["callbacks"][key]]
                    expected = [] if role == "ended" else [6] if length == "short" else [4,5,6]
                    require(ids == expected and span["writers"][key] == int(role == "live"), "span")


def main():
    require(len(sys.argv) == 1, "no arguments")
    path = Path(__file__).resolve().parents[1] / "evidence" / "room-binding.jsonl"
    with path.open("rb") as stream:
        raw = stream.read(65537)
    rows = load(raw)
    verify(rows)
    for case in ("truncated", "coverage", "atomic", "withheld", "span"):
        bad = deepcopy(rows)
        try:
            if case == "truncated":
                load(raw[:-1])
            elif case == "coverage":
                del bad["noetic", "RNX1"]
            elif case == "atomic":
                bad["humble", "RoomAtomic"]["replies"][-1] = "accepted"
            elif case == "withheld":
                next(t for t in bad["jazzy", "RoomBinding"]["trace"] if t[2] == "cached_active")[-1] = 12
            else:
                bad["jazzy", "RoomSpan"]["callbacks"]["ended_long_temperature"] = [[5, 0]]
            verify(bad)
        except ValueError as exc:
            require(str(exc) == ("changed evidence" if case == "truncated" else case), case)
        else:
            raise ValueError("accepted mutation " + case)
    print("Room compatibility v1 | offline only | 19 summaries | 5 rejected mutations")
    print("Noetic echo only | Humble + Jazzy history, parameters, binding, QoS | retries off")


if __name__ == "__main__":
    main()
