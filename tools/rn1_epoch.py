# SPDX-License-Identifier: MIT
"""RNE1. One trusted offline RN1 reader. No automatic rebind, replay or retry."""
from hashlib import sha256
import io
import re
from typing import NamedTuple

from . import rove_node as rn

Origin = tuple[int, int, int]  # logical source, simulated clock, source epoch
AGE_NS = 8 * rn.MS
MAX_ROWS = 64
MAX_ARCHIVE = 128 * MAX_ROWS + 81
MAX_FRAME = 166
MAX_SEAL = 144
NUM = rb"([1-9][0-9]{0,9}) "
HEAD = re.compile(b"RNE1 " + NUM * 3)
CLOSE = re.compile(HEAD.pattern + rb"H ([1-9][0-9]?) (0|[1-9][0-9]{0,18}) ([0-9a-f]{64})\n")


class Decision(NamedTuple):
    state: str
    reason: str
    origin: Origin | None = None
    row: dict | None = None


class Recording(NamedTuple):
    archive: bytes
    seal: bytes
    pin: str  # retain with the independently selected origin, away from the recording


def _valid(key):
    return (type(key) is tuple and len(key) == 3 and
            all(type(n) is int and 0 < n < 2**31 for n in key))


def _scope(expected, supplied):
    if supplied is None:
        return Decision("unknown", "origin_missing")
    if not _valid(supplied) or supplied != expected:
        return Decision("rejected", "wrong_origin")
    return None


def _seal(key, total, now, data):
    return ("RNE1 %d %d %d H %d %d %s\n" %
            (*key, total, now, sha256(data).hexdigest())).encode("ascii")


class Reader:
    """Serialized local simulated observations. Each epoch uses fresh RN1 state."""

    def __init__(self):
        self._key = None
        self._node = None

    def open(self, key, count):
        if self._node is not None:
            return Decision("rejected", "active")
        if key is None:
            return Decision("unknown", "origin_missing")
        if not _valid(key) or type(count) is not int or not 1 <= count <= MAX_ROWS:
            return Decision("rejected", "selection")
        if self._key and (key[0] != self._key[0] or key[2] != self._key[2] + 1):
            return Decision("rejected", "successor")
        self._buffer = io.BytesIO()
        self._recorder = rn.Recorder(self._buffer)
        self._latest = {}
        self._time_known = True
        self._expected, self._count = count, 0
        self._node = rn.Node({k: rn.Intent(age=AGE_NS) for k in rn.FIELDS})
        self._key = key
        return Decision("opened", "explicit", key)

    def _stop(self):
        self._node.close()
        self._node = self._buffer = self._recorder = None
        self._latest.clear()

    def _check(self, key):
        if self._node is None:
            return Decision("rejected", "closed")
        return _scope(self._key, key)

    def abandon(self, key):
        if problem := self._check(key):
            return problem
        self._stop()
        return Decision("unknown", "abandoned")

    def advance(self, key, now):
        if problem := self._check(key):
            return problem
        self._time_known = False
        if now is None:
            return Decision("unknown", "time_missing")
        if type(now) is not int or not 0 <= now < 2**63:
            return Decision("rejected", "invalid_time")
        if now < self._node.now:
            self._stop()
            return Decision("rejected", "visibility_order")
        self._node.advance(now)
        self._time_known = True
        return Decision("advanced", "floor", key)

    def feed(self, frame):
        if self._node is None:
            return Decision("rejected", "closed")
        if type(frame) is not bytes or len(frame) > MAX_FRAME:
            return Decision("rejected", "frame")
        header = HEAD.match(frame)
        if header:
            if problem := _scope(self._key, tuple(map(int, header.groups()))):
                return problem
        elif not frame.startswith(b"RN1 "):
            return Decision("rejected", "frame")
        raw = frame[header.end():] if header else frame
        try:
            row = rn.decode(raw)
        except ValueError:
            return Decision("rejected", "frame")
        if not header:
            return Decision("unknown", "origin_missing")
        if not self._time_known:
            return Decision("unknown", "time_missing")
        if self._count == self._expected:
            return Decision("rejected", "limit")
        previous = self._latest.get(row["kind"])
        if row["seq"] != (previous["seq"] if previous else 0) + 1:
            return Decision("rejected", "sequence")
        if previous and row["capture"] <= previous["capture"]:
            return Decision("rejected", "capture_order")
        if row["visible"] < self._node.now:
            self._stop()
            return Decision("rejected", "visibility_order")
        # Every kind has exactly one intent, no notifications or predictions.
        try:
            event, = self._node.feed(raw)
            self._recorder.append(raw)
        except Exception:
            self._stop()  # never continue a possibly half-recorded epoch
            raise
        self._count += 1
        self._latest[row["kind"]] = event
        return Decision(event["event"], "row", self._key, event.copy())

    def current(self, key, at=None, *, kind=3):
        """Only at a confirmed reader tick. Never project a prior value forward."""
        if problem := self._check(key):
            return problem
        if at is None or not self._time_known:
            return Decision("unknown", "time_missing")
        if type(at) is not int or not 0 <= at < 2**63:
            return Decision("rejected", "invalid_time")
        if at < self._node.now:
            return Decision("rejected", "past_query")
        if at > self._node.now:
            return Decision("unknown", "advance_required")
        if type(kind) is not int or kind not in rn.FIELDS:
            return Decision("rejected", "kind")
        row = self._latest.get(kind)
        if row is None:
            return Decision("unknown", "not_visible")
        if self._node.now - row["capture"] >= AGE_NS:
            return Decision("expired", "age")
        return Decision("current", "eligible", key, row.copy())

    def finish(self, key):
        """Local closure evidence only. No claim of producer or application completion."""
        if problem := self._check(key):
            return problem, None
        try:
            if not self._time_known:
                return Decision("unknown", "time_missing"), None
            if self._count != self._expected:
                return Decision("unknown", "incomplete"), None
            self._recorder.finish()
            data = self._buffer.getvalue()
            seal = _seal(key, self._count, self._node.now, data)
            return Decision("sealed", "local", key), Recording(data, seal, sha256(seal).hexdigest())
        finally:
            self._stop()


def review(key, held, raw, proof, at, kind=3):
    """Read only. Both key and held pin must come from the independent selection."""
    if raw is None:
        return Decision("unknown", "archive_missing")
    if type(raw) is not bytes or not 0 < len(raw) <= MAX_ARCHIVE:
        return Decision("rejected", "archive")
    try:
        rows = list(rn.history(raw.splitlines(keepends=True)))
    except ValueError:
        return Decision("rejected", "archive")
    if not 1 <= len(rows) <= MAX_ROWS:
        return Decision("rejected", "archive")
    if key is None or held is None or proof is None:
        return Decision("unknown", "evidence_missing")
    mismatch = Decision("rejected", "evidence_mismatch")
    if (not _valid(key) or type(held) is not str or type(proof) is not bytes or
            len(proof) > MAX_SEAL or sha256(proof).hexdigest() != held):
        return mismatch
    match = CLOSE.fullmatch(proof)
    if not match:
        return mismatch
    end = int(match[5])
    if end >= 2**63 or end < rows[-1]["visible"] or proof != _seal(key, len(rows), end, raw):
        return mismatch
    if at is None:
        return Decision("unknown", "time_missing")
    if type(at) is not int or not 0 <= at < 2**63:
        return Decision("rejected", "invalid_time")
    if type(kind) is not int or kind not in rn.FIELDS:
        return Decision("rejected", "kind")
    if at > end:
        return Decision("unknown", "outside_recording")
    for row in reversed(rows):
        if row["kind"] == kind and row["visible"] <= at:
            age = "eligible_then" if at - row["capture"] < AGE_NS else "expired_then"
            return Decision("history", age, key, row)
    return Decision("unknown", "not_visible")
