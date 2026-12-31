# SPDX-License-Identifier: MIT
"""Read one preverified synthetic reader window as scoped RN1 batch references."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from typing import NamedTuple

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import rn1_epoch as epoch
from tools import rove_node as rn

LIMIT = 65536
MAX = (1 << 53) - 1
# The enclosing source query uses whole ms. Its projected cut may be finer.
MAX_ARCHIVE_CUT_NS = (MAX // rn.MS) * rn.MS
WINDOW = "kinet.reader-window/1"
REPORT = "rove.reader-references/1"
UNITS = {"light": "lx", "mass": "g", "surface": "mCel"}
STAGES = ("delivered_to_reader_ns", "processed_ns", "ready_ns")
HEADER = {"schema", "group", "session", "reader", "source", "unit", "start_ms",
          "end_ms", "clock", "at_ns", "downstream_delivery_ns", "rows"}
FIELDS = {"seq", "capture_ms", "visible_ms", "value", "clock_id", "tick_unit", "epoch",
          "mapping_known_ns", "receipt_confirmed_ns", "evidence_known_ns", *STAGES}


class Handoff(NamedTuple):
    report: dict
    index: epoch.Recording | None  # reference positions only, never scalar measurements


class Refusal(ValueError):
    pass


def _check(ok, reason):
    if not ok:
        raise Refusal(reason)


def _num(value, lo=0, hi=MAX):
    _check(type(value) is int and lo <= value <= hi, "integer_range")
    return value


def _bytes(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("ascii")


def _window(data, pin):
    _check(type(data) is bytes and 0 < len(data) <= LIMIT, "size_or_type")
    _check(type(pin) is str and sha256(data).hexdigest() == pin, "window_digest")
    try:
        w = json.loads(data.decode("ascii"))
        canonical = _bytes(w)
    except (ValueError, RecursionError, OverflowError):
        raise Refusal("invalid_json") from None
    _check(canonical == data, "noncanonical")
    _check(type(w) is dict and w.get("schema") == WINDOW, "window_required")
    _check(w.keys() == HEADER, "window_fields")
    _check(w["clock"] == "sim-ns" and w["downstream_delivery_ns"] is None,
           "clock_or_delivery")
    _check(type(w["rows"]) is list and len(w["rows"]) <= epoch.MAX_ROWS, "row_limit")
    return w


def _selection(w, scope, clock, origin, at):
    _check(type(scope) is tuple and len(scope) == 4 and
           type(clock) is tuple and len(clock) == 3 and
           type(origin) is tuple and len(origin) == 3, "selection")
    for name in (*scope, clock[0]):
        _check(type(name) is str and re.fullmatch(r"[a-z][a-z0-9-]{0,31}", name), "name")
    _check(clock[1] in ("ns", "us"), "tick_unit")
    _num(clock[2], 1)
    for component in origin:
        _num(component, 1, 2**31-1)
    _check((w["group"], w["session"], w["reader"], w["source"]) == scope, "scope")
    _check(scope[3] in UNITS and w["unit"] == UNITS[scope[3]], "unit")
    _check(_num(w["at_ns"]) == _num(at), "cutoff")
    _check(at <= MAX_ARCHIVE_CUT_NS, "archive_cutoff")
    _num(w["end_ms"], _num(w["start_ms"]), at // rn.MS)


def _admit(w, clock):
    previous_seq = previous_capture = -1
    for r in w["rows"]:
        _check(type(r) is dict and r.keys() == FIELDS, "row_fields")
        _check((r["clock_id"], r["tick_unit"], _num(r["epoch"], 1)) == clock, "row_clock")
        _num(r["value"], -100000 if w["source"] == "surface" else 0, 1000000)
        seq = _num(r["seq"], 0, 63)
        captured = _num(r["capture_ms"], w["start_ms"], w["end_ms"])
        _check(seq > previous_seq, "source_sequence")
        _check(captured > previous_capture, "unrepresentable_capture")
        previous_seq, previous_capture = seq, captured
        # Overlap is allowed. Each endpoint has to progress through the stages.
        lo = hi = _num(r["visible_ms"], captured, MAX // rn.MS) * rn.MS
        for stage in STAGES:
            pair = r[stage]
            _check(type(pair) is list and len(pair) == 2, "interval")
            left, right = map(_num, pair)
            _check(lo <= left <= right and hi <= right, "stage_order")
            lo, hi = left, right
        confirmed = _num(r["receipt_confirmed_ns"])
        _check(hi <= confirmed, "ready_unconfirmed")
        known = max(confirmed, _num(r["mapping_known_ns"]))
        _check(_num(r["evidence_known_ns"]) == known, "knowledge_mismatch")
        _check(known <= w["at_ns"], "after_cutoff")


def _index(rows, origin, cutoff):
    """Build only after checking the entire projection. No raw stream escapes."""
    reader = epoch.Reader()
    _check(reader.open(origin, len(rows)).state == "opened", "index_open")
    prefix = "RNE1 %d %d %d RN1 lab 3 " % origin
    for number, row in enumerate(rows, 1):
        # At T we can issue a reference to this row. Earlier visibility of the
        # original source is retained in the window, never used to backdate it.
        captured = row["capture_ms"] * rn.MS
        frame = f"{prefix}{number} {captured} {cutoff} {row['seq']}\n"
        reply = reader.feed(frame.encode("ascii"))
        _check(reply.state in ("measurement", "late"), "index_row")
    status, index = reader.finish(origin)
    _check(status.state == "sealed" and index is not None, "index_close")
    last = epoch.review(origin, index.pin, index.archive, index.seal, cutoff)
    _check(last.state == "history" and last.row["value"] == rows[-1]["seq"], "index_review")
    return index


def _answer(state, reason, index=None, **body):
    return Handoff(dict(schema=REPORT, state=state, reason=reason, current=False,
                        downstream_delivery_ns=None, retry=False, **body), index)


def receive(data, *, scope, clock, origin, at_ns, pin):
    """Read exact bytes with independent expectations, without loading an exporter.

    scope=(group, session, reader, source), clock=(id, tick unit, external epoch).
    origin=(local source, local clock, local epoch) names this one offline index.
    pin is the SHA-256 of the approved projection, including its final LF.
    """
    if data is None or (type(data) is bytes and not data):
        return _answer("unknown", "missing_window")
    if any(v is None for v in (scope, clock, origin, at_ns, pin)):
        return _answer("unknown", "missing_selection")
    try:
        w = _window(data, pin)
        _selection(w, scope, clock, origin, at_ns)
        _admit(w, clock)
        rows = w["rows"]
        context = {name: w[name] for name in ("group", "session", "reader", "source",
                   "unit", "clock", "at_ns", "start_ms", "end_ms")}
        context["window_sha256"] = pin
        if not rows:
            return _answer("empty", "no_supported_rows", selection=context, rows=[],
                           row_clock_verified=False)
        index = _index(rows, origin, at_ns)
        # A batch index alone is identical when only the source values change.
        # Keep both digests. The seal does not bind the original window by itself.
        refs = [dict(rn1_seq=i, reference_age="eligible_then" if
                     at_ns - r["capture_ms"]*rn.MS < epoch.AGE_NS else "expired_then",
                     observation=r) for i, r in enumerate(rows, 1)]
        return _answer("history", "exact_cut", index, selection=context, rows=refs,
                       row_clock_verified=True, local_origin=list(origin), seal_sha256=index.pin)
    except Refusal as exc:
        return _answer("rejected", str(exc))


def _decimal(token):
    if not re.fullmatch("0|[1-9][0-9]{0,15}", token):
        raise argparse.ArgumentTypeError("expected nonnegative decimal integer")
    return int(token)


def main():
    parser = argparse.ArgumentParser(description="Read one synthetic window on stdin / 从标准输入只读合成窗口",
                                     allow_abbrev=False)
    parser.add_argument("--scope", nargs=4, required=True, metavar=("GROUP", "SESSION", "READER", "SOURCE"))
    parser.add_argument("--clock", nargs=3, required=True, metavar=("NAME", "UNIT", "EPOCH"))
    parser.add_argument("--local", nargs=3, required=True, type=_decimal, metavar=("SOURCE", "CLOCK", "EPOCH"))
    parser.add_argument("--at-ns", type=_decimal, help="expected cut / 预期时刻")
    parser.add_argument("--sha256", help="separately retained window digest / 另存的窗口摘要")
    args = parser.parse_args()
    try:
        expected = (args.clock[0], args.clock[1], _decimal(args.clock[2]))
    except argparse.ArgumentTypeError as exc:
        parser.error(str(exc))
    result = receive(sys.stdin.buffer.read(LIMIT+1), scope=tuple(args.scope), clock=expected,
                     origin=tuple(args.local), at_ns=args.at_ns, pin=args.sha256)
    sys.stdout.buffer.write(_bytes(result.report))
    return {"history": 0, "empty": 0, "unknown": 3, "rejected": 2}[result.report["state"]]


if __name__ == "__main__":
    sys.exit(main())
