# SPDX-License-Identifier: MIT
"""Ordinary RN1 caller over the same bounded, synthetic, single-cut projection.
No imports of the RNE1 adapter or of any other project's implementation.
"""
from hashlib import sha256
from io import BytesIO
import json
import re

from tools import rove_node as rn

TOP = sorted("schema reader source session unit clock group start_ms end_ms at_ns rows downstream_delivery_ns".split())
TIMES = ("delivered_to_reader_ns", "processed_ns", "ready_ns")
ITEM = sorted(["seq", "value", "epoch", "clock_id", "tick_unit", "visible_ms", "capture_ms",
               "receipt_confirmed_ns", "mapping_known_ns", "evidence_known_ns", *TIMES])
UNITS = {"light": ("lx", 0), "mass": ("g", 0), "surface": ("mCel", -100000)}


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode("ascii")


def require(ok):
    if not ok:
        raise ValueError("refuse")


def pos(n, low=0, upper=9007199254740991):
    require(type(n) is int and low <= n <= upper)
    return n


def compare(data, *, scope, clock, origin, at_ns, pin):
    """Return (state, original rows, age labels, RN1 history, seal)."""
    if (data is None or data == b"" or
            any(v is None for v in (scope, clock, origin, at_ns, pin))):
        return "unknown", [], [], None, None
    try:
        return ordinary(data, scope, clock, origin, at_ns, pin)
    except (ValueError, TypeError, KeyError, RecursionError, OverflowError):
        return "rejected", [], [], None, None


def ordinary(raw, scope, clock, origin, cutoff, pin):
    require(type(raw) is bytes and 0 < len(raw) <= 65536 and sha256(raw).hexdigest() == pin)
    w = json.loads(raw.decode("ascii"))
    require(encoded(w) == raw and type(w) is dict and sorted(w) == TOP)
    require(w["schema"] == "kinet.reader-window/1" and w["clock"] == "sim-ns")
    require(w["downstream_delivery_ns"] is None and pos(w["at_ns"]) == pos(cutoff))
    # Can any representable whole-ms selection cover this ns cutoff?
    whole, remainder = divmod(cutoff, 1000000)
    require(whole + int(remainder != 0) <= 9007199254)
    require(all(type(x) is tuple for x in (scope, clock, origin)))
    require(len(origin) == 3 and len(clock) == 3)
    for local in origin:
        pos(local, 1, 2147483647)
    require(tuple(w[name] for name in ("group", "session", "reader", "source")) == scope)
    for word in (*scope, clock[0]):
        require(re.fullmatch("[a-z][a-z0-9-]{0,31}", word))
    pos(clock[2], 1)
    require(clock[1] in ("us", "ns"))
    symbol, minimum = UNITS[scope[-1]]
    require(w["unit"] == symbol and pos(w["start_ms"]) <= pos(w["end_ms"]) <= cutoff//1000000)
    rows = w["rows"]
    require(type(rows) is list and len(rows) <= 64)
    if not rows:
        return "empty", [], [], None, None
    last_seq, last_capture = -1, -1
    buffer = BytesIO()
    recorder = rn.Recorder(buffer)
    ages = []
    for i, r in enumerate(rows, 1):
        require(type(r) is dict and sorted(r) == ITEM)
        seq = pos(r["seq"], last_seq+1, 63)
        pos(r["value"], minimum, 1000000)
        t = pos(r["capture_ms"], max(w["start_ms"], last_capture+1), w["end_ms"])
        last_seq, last_capture = seq, t
        require((r["clock_id"], r["tick_unit"], pos(r["epoch"], 1)) == clock)
        intervals = [r[x] for x in TIMES]
        for iv in intervals:
            require(type(iv) is list and len(iv) == 2 and pos(iv[0]) <= pos(iv[1]))
        confirm = pos(r["receipt_confirmed_ns"])
        mapping = pos(r["mapping_known_ns"])
        require(pos(r["evidence_known_ns"]) == max(mapping, confirm) <= cutoff)
        visible = pos(r["visible_ms"], t)*1000000
        for lo_or_hi in zip(*intervals):
            path = (visible, *lo_or_hi, confirm)
            require(tuple(sorted(path)) == path)
        captured = t*1000000
        recorder.append(f"RN1 lab 3 {i} {captured} {cutoff} {seq}\n".encode())
        ages.append("eligible_then" if cutoff < captured + 8000000 else "expired_then")
    recorder.finish()
    raw = buffer.getvalue()
    require([r["value"] for r in rn.history(BytesIO(raw))] == [r["seq"] for r in rows])
    s, c, g = origin
    seal = f"RNE1 {s} {c} {g} H {len(rows)} {cutoff} {sha256(raw).hexdigest()}\n".encode()
    return "history", rows, ages, raw, seal
