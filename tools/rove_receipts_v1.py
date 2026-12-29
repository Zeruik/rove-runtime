# SPDX-License-Identifier: MIT
"""Internal Room receipt rules v1. Trusted local evidence, no I/O or dispatch."""
from hashlib import sha256
import json
import re
from typing import NamedTuple

VERSION = 1


class Review(NamedTuple):
    audit: str
    caller: str
    reason: str


def _valid(key):
    if type(key) is not tuple or len(key) != 5:
        return False
    sid, stamp, reader, epoch, op = key
    if type(stamp) is str:
        stamp = (stamp,)
    if type(stamp) is not tuple or len(stamp) not in (1, 3):
        return False
    return (all(type(v) is str and re.fullmatch("[0-9a-f]{32}", v) for v in (sid, *stamp[1:]))
            and type(stamp[0]) is str and bool(re.fullmatch("[0-9a-f]{64}", stamp[0]))
            and type(reader) is str and reader in ("A", "B")
            and type(epoch) is int and 0 < epoch < 2**63
            and type(op) is int and 0 < op < 2**63)


def observe(expected, recorded, versions, reply_key=None, status=None):
    """One immutable selection and trusted gate snapshot. A request alone is pending."""
    if not _valid(expected) or not _valid(recorded) or recorded != expected:
        return Review("unknown", "unknown", "unmatched")
    if type(versions) not in (list, tuple) or len(versions) not in (2, 3):
        return Review("unknown", "unknown", "unconfirmed")
    for number, item in enumerate(versions, 1):
        if (type(item) not in (tuple, list) or len(item) != 2 or type(item[0]) is not int
                or item[0] != number or type(item[1]) is not str):
            return Review("unknown", "unknown", "unconfirmed")
    path = [v[1] for v in versions]
    terminal = path[-1]
    if path[:-1] not in (["pending"], ["pending", "requested"]) or terminal not in ("history", "cancelled"):
        return Review("unknown", "unknown", "unconfirmed")
    audit = "committed" if terminal == "history" else "cancelled"
    if status is None:
        return Review(audit, "unknown", "missing")
    if not _valid(reply_key) or reply_key != expected:
        return Review(audit, "unknown", "unmatched")
    if status != terminal:
        return Review(audit, "unknown", "conflict")
    return Review(audit, terminal, "confirmed")


def _encode(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode("ascii")


def verify_rows(expected, archive_pin, rows, body, commit, receipt=b""):
    """Exact result/1 bytes from a caller-verified RN1 projection. Direct reads only."""
    if (not _valid(expected) or type(archive_pin) is not str or not re.fullmatch("[0-9a-f]{64}", archive_pin)
            or type(rows) not in (list, tuple) or not 1 <= len(rows) <= 64
            or any(type(b) is not bytes or len(b) > 8192 for b in (body, commit, receipt))):
        return Review("unknown", "unknown", "invalid")
    versions = [[1, "pending"], [2, "history"]]
    if (body != _encode(["result/1", expected, archive_pin, rows]) or
            commit != _encode(["commit/1", expected, sha256(body).hexdigest(), versions])):
        return Review("unknown", "unknown", "unconfirmed")
    if not receipt:
        return observe(expected, expected, versions)
    if receipt != _encode(["receipt/1", expected, sha256(commit).hexdigest(), "history"]):
        return Review("committed", "unknown", "invalid-receipt")
    return observe(expected, expected, versions, expected, "history")


def verify(expected, archive_pin, raw, body, commit, receipt=b""):
    """Validate complete RN1 history with the sibling SDK reader before returning a decision."""
    from .rove_node import history
    if type(raw) is not bytes or len(raw) > 8192 or sha256(raw).hexdigest() != archive_pin:
        return Review("unknown", "unknown", "archive")
    try:
        rows = [(r["kind"], r["seq"], r["value"]) for r in history(raw.splitlines(True))]
    except ValueError:
        return Review("unknown", "unknown", "archive")
    return verify_rows(expected, archive_pin, rows, body, commit, receipt)


def cancellation_request(expected, cancel_id, archive_pin):
    """One cancellation per selected read. Keep both IDs outside the result directory."""
    if (not _valid(expected) or type(cancel_id) is not int or not 0 < cancel_id < 2**63
            or cancel_id == expected[-1] or type(archive_pin) is not str
            or not re.fullmatch("[0-9a-f]{64}", archive_pin)):
        raise ValueError("invalid cancellation identity")
    return _encode(["cancel-request/1", expected, cancel_id, archive_pin])


def verify_cancel(expected, cancel_id, archive_pin, raw, request, decision=b"", ack=b"",
                  *, body=b"", commit=b""):
    """Review the cancellation reply separately from delivery of read results."""
    from .rove_node import history
    invalid = Review("unknown", "unknown", "invalid")
    if any(type(b) is not bytes or len(b) > 8192 for b in (raw, request, decision, ack, body, commit)):
        return invalid
    try:
        if request != cancellation_request(expected, cancel_id, archive_pin):
            return invalid
        if sha256(raw).hexdigest() != archive_pin:
            return invalid
        rows = [(r["kind"], r["seq"], r["value"]) for r in history(raw.splitlines(True))]
    except ValueError:
        return invalid
    if not 1 <= len(rows) <= 64:
        return invalid
    if not decision:
        return invalid if ack or body or commit else Review("unknown", "unknown", "requested")

    terminal = "history" if body or commit else "cancelled"
    versions = [[1, "pending"], [2, "requested"], [3, terminal]]
    if terminal == "history":
        if (body != _encode(["result/1", expected, archive_pin, rows]) or
                commit != _encode(["commit/1", expected, sha256(body).hexdigest(), versions])):
            return invalid
    link = sha256(commit).hexdigest() if commit else None
    if decision != _encode(["cancel-decision/1", sha256(request).hexdigest(), versions, link]):
        return invalid
    audit = observe(expected, expected, versions).audit
    if not ack:
        return Review(audit, "unknown", "missing")
    answer = "cancelled" if terminal == "cancelled" else "too-late"
    if ack != _encode(["cancel-ack/1", sha256(decision).hexdigest(), answer]):
        return Review(audit, "unknown", "invalid-receipt")
    return Review(audit, answer, "confirmed")
