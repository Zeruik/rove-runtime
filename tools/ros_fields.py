#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline field mapper only. No ROS imports, CDR codec, discovery or live endpoints."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from link import frame, BODY, WIDTH, MAX_SEQ


def integer(x, low, high):
    if type(x) is not int or not low <= x <= high:
        raise ValueError("integer range")
    return x


def real(x, low, high):
    if type(x) not in (float, int) or not low <= x <= high or not math.isfinite(x):
        raise ValueError("measurement range")
    return float(x)


def fields(value, names):
    if not isinstance(value, dict) or set(value) != set(names.split()):
        raise ValueError("missing or unrecognized field")
    return value


def to_ros(wire: bytes, generation: int) -> dict:
    """ROS 2 has no header sequence. The caller must retain that value separately."""
    integer(generation, 1, 2)
    if len(wire) != WIDTH:
        raise ValueError("frame width")
    seq, ns, c, variance = BODY.unpack_from(wire)[6:]
    if wire != frame(1, seq, ns, c, variance):
        raise ValueError("invalid temperature")
    sec, sub = divmod(ns, 1_000_000_000)
    if generation == 1:
        header = {"seq": integer(seq, 1, 2**32-1),
                  "stamp": {"secs": integer(sec, 0, 2**32-1), "nsecs": sub}}
    else:
        header = {"stamp": {"sec": integer(sec, 0, 2**31-1), "nanosec": sub}}
    header["frame_id"] = "lab_probe"
    return {"header": header, "temperature": c, "variance": variance}


def from_ros(message: dict, generation: int, sequence=None) -> bytes:
    integer(generation, 1, 2)
    fields(message, "header temperature variance")
    h = fields(message["header"], "stamp frame_id seq" if generation == 1 else "stamp frame_id")
    if h["frame_id"] != "lab_probe":
        raise ValueError("unmapped frame")
    if generation == 1:
        if sequence is not None:
            raise ValueError("sequence belongs to header")
        seq = integer(h["seq"], 1, 2**32-1)
        stamp = fields(h["stamp"], "secs nsecs")
        sec, sub = integer(stamp["secs"], 0, 2**32-1), stamp["nsecs"]
    else:
        seq = integer(sequence, 1, MAX_SEQ)
        stamp = fields(h["stamp"], "sec nanosec")
        sec, sub = integer(stamp["sec"], 0, 2**31-1), stamp["nanosec"]
    ns = sec * 1_000_000_000 + integer(sub, 0, 999_999_999)
    return frame(1, seq, ns, real(message["temperature"], -273.15, 10000),
                 real(message["variance"], 0, 1e12))


def trigger_request(request: dict, correlation: int) -> bytes:
    fields(request, "")
    return frame(3, integer(correlation, 1, MAX_SEQ))


def trigger_result(reply: bytes, correlation: int) -> dict:
    if reply != frame(4, integer(correlation, 1, MAX_SEQ)):
        raise ValueError("missing or invalid response")
    return {"success": True, "message": "active"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ros", type=int, required=True, choices=[1,2])
    args = p.parse_args()
    sample = frame(1, 7, 1_250_000_000, 20.4, 0.04)
    mapped = to_ros(sample, args.ros)
    restored = from_ros(mapped, args.ros, 7 if args.ros == 2 else None)
    if restored != sample:
        raise RuntimeError("field mismatch")
    print(json.dumps({"scope": "offline_fields_only", "ros": args.ros, "mapped": mapped,
                      "external_sequence_required": args.ros == 2, "round_trip": True}))


if __name__ == "__main__":
    main()
