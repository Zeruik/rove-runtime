# SPDX-License-Identifier: MIT
"""Offline Noetic/Jazzy RelativeHumidity fields for the trusted synthetic room only."""
import argparse
import asyncio
import json
import math
from pathlib import Path
import re
import sys

if __package__:
    from .observation_entry import Session
    from .rove_graph import require
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from tools.observation_entry import Session
    from tools.rove_graph import require


def exact(obj, names):
    require(type(obj) is dict and set(obj) == set(names.split()), "field_set")


def uint(x, maximum, minimum=0):
    require(type(x) is int and minimum <= x <= maximum, "integer_range")
    return x


def profile(ros):
    return ("sensor_msgs/RelativeHumidity", "sensor_msgs/msg/RelativeHumidity")[
        uint(ros, 2, 1)-1]


def metadata(side, ros):
    exact(side, "schema type session clock topic seq capture visible taken")
    require(side["schema"] == "RRH1" and side["type"] == profile(ros)
            and side["clock"] == "sim_ns" and side["topic"] == "/room/humidity"
            and type(side["session"]) is str and re.fullmatch("[0-9a-f]{32}", side["session"]),
            "context")
    seq = uint(side["seq"], 2**32-1 if ros == 1 else 2**63-1, 1)
    capture = uint(side["capture"], 2**63-1)
    visible = uint(side["visible"], 2**63-1, capture)
    taken = uint(side["taken"], 2**63-1, visible)
    require(taken - capture < 8_000_000, "expired")
    sec, ns = divmod(capture, 1_000_000_000)
    uint(sec, 2**(32 if ros == 1 else 31)-1)
    if ros == 1:
        return dict(seq=seq, stamp=dict(secs=sec, nsecs=ns), frame_id="room_air")
    return dict(stamp=dict(sec=sec, nanosec=ns), frame_id="room_air")


def project(event, ros):
    """Only a fresh RFM1 handoff. Caller has already selected the room topic."""
    exact(event, "schema session reader generation kind event at seq row topic")
    require(event["topic"] == "/room/humidity" and event["reader"] == "air"
            and uint(event["generation"], 1, 1) == 1, "room_binding")
    row = event["row"]
    exact(row, "schema source event at kind seq capture visible value unit")
    require((event["schema"], event["event"], row["schema"], row["source"], row["event"],
             row["unit"]) == ("RFM1", "observation", "RN1", "lab", "measurement", "m%RH"),
            "observation_required")
    require(uint(row["kind"], 2) == uint(event["kind"], 2) == 2
            and uint(event["seq"], 2**63-1) == row["seq"]
            and uint(row["at"], 2**63-1) == row["visible"], "source_mismatch")
    side = dict(schema="RRH1", type=profile(ros), session=event["session"], clock="sim_ns",
                topic="/room/humidity", seq=row["seq"], capture=row["capture"],
                visible=row["visible"], taken=event["at"])
    message = dict(header=metadata(side, ros), relative_humidity=uint(row["value"], 100000)/100000,
                   variance=0.0)
    return message, side


def import_fields(message, side, ros, *, session, expected_seq):
    """Validate against a consumer's independent session and sequence cursor."""
    exact(message, "header relative_humidity variance")
    header = metadata(side, ros)
    require(side["session"] == session and side["seq"] == uint(expected_seq, 2**63-1, 1),
            "sequence_or_session")
    h = message["header"]
    exact(h, "seq stamp frame_id" if ros == 1 else "stamp frame_id")
    exact(h["stamp"], "secs nsecs" if ros == 1 else "sec nanosec")
    require(h == header and all(type(x) is int for x in h["stamp"].values())
            and (ros == 2 or type(h["seq"]) is int), "header_mismatch")
    require(type(message["variance"]) in (float, int) and message["variance"] == 0,
            "variance_not_representable")
    ratio = message["relative_humidity"]
    require(type(ratio) is float and math.isfinite(ratio) and 0 <= ratio <= 1, "fraction")
    value = round(ratio * 100000)
    require(value/100000 == ratio, "precision_loss")
    return dict(event="mapped", seq=side["seq"], capture=side["capture"],
                unit="m%RH", value=value, variance=None)


def verify_stream(pairs, originals, ros):
    """Compare a full offline round trip with independently retained source handoffs."""
    require(len(pairs) == len(originals) > 0, "coverage")
    session = originals[0]["session"]
    last = -1
    checked = []
    for seq, ((message, side), original) in enumerate(zip(pairs, originals), 1):
        row = import_fields(message, side, ros, session=session, expected_seq=seq)
        require(row["capture"] > last, "clock_regression")
        require((message, side) == project(original, ros), "original_mismatch")
        last = row["capture"]
        checked.append(row)
    return checked


async def room(producer, archive):
    async with Session(producer) as session:
        reader = session.subscribe("air", "/room/humidity", "humidity/1")
        session.start(archive)
        events = []
        while True:
            e = await reader.read()
            if e["event"] == "end":
                break
            require(e["event"] == "observation", "incomplete_live_stream")
            events.append(dict(e, topic=session.topics["/room/humidity"].name))
        receipt = await session.finish()
        require(len(events) == receipt["counts"][2], "coverage")
        return events


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("producer")
    cli.add_argument("archive")
    cli.add_argument("--ros", type=int, required=True, choices=(1, 2))
    args = cli.parse_args()
    try:
        observations = asyncio.run(room(args.producer, args.archive))
        pairs = [project(e, args.ros) for e in observations]
        verify_stream(pairs, observations, args.ros)
        for msg, side in pairs:
            print(json.dumps(dict(fields=msg, context=side)))
    except (OSError, ValueError, asyncio.TimeoutError) as exc:
        sys.exit("Mapping rejected: " + (str(exc) if isinstance(exc, ValueError)
                                        else type(exc).__name__))
