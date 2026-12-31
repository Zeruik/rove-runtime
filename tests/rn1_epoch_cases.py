# SPDX-License-Identifier: MIT
"""Frozen synthetic batch expectations. Only standard Python, no Rove imports."""
from hashlib import sha256

A = (7, 11, 1)  # logical source, simulation clock, source generation
B = (7, 12, 2)
C = (7, 12, 3)
MS = 1000000
ROWS = (b"RN1 lab 3 1 0 1000000 41\n",
        b"RN1 lab 3 2 2000000 10000000 42\n",
        b"RN1 lab 3 3 11000000 12000000 43\n",
        b"RN1 lab 3 4 12000000 12000000 44\n")
RAW = b"".join(ROWS)
SLOW = b"RN1 lab 3 2 1000000 7000000 99\n"
ARCHIVE = b"RN1-HISTORY\n" + RAW + b"END " + sha256(RAW).hexdigest().encode() + b"\n"
OLD = "97a8192136c75e72dd37e1bfbe778c1ad803f52d587f1a8533274c6839617065"
EVENTS = ("measurement", "late", "measurement", "measurement")
# (query ns, disposition, reason, last visible sequence if disclosed).
AS_OF = (
    (0, "unknown", "not_visible", None),
    (999999, "unknown", "not_visible", None),
    (1000000, "history", "eligible_then", 1),
    (7999999, "history", "eligible_then", 1),
    (8000000, "history", "expired_then", 1),
    (9999999, "history", "expired_then", 1),
    (10000000, "history", "expired_then", 2),
    (11999999, "history", "expired_then", 2),
    (12000000, "history", "eligible_then", 4),
    (12000001, "unknown", "outside_recording", None),
)


def prefix(key):
    return ("RNE1 %d %d %d " % key).encode("ascii")


def seal(key):
    return prefix(key) + b"H 4 12000000 " + sha256(ARCHIVE).hexdigest().encode() + b"\n"


def pin(key):
    return sha256(seal(key)).hexdigest()


# Same trusted inputs to both approaches. The reference only covers the fixed
# trace. It models a caller that explicitly checks scope, positions and age.
def reference(key, packet, position, floor):
    if packet in ROWS:
        return "unknown", "origin_missing"
    if not packet.startswith(prefix(key)):
        return "rejected", "wrong_origin"
    raw = packet[len(prefix(key)):]
    if raw == SLOW and floor > 7000000:
        return "rejected", "visibility_order"
    if position >= len(ROWS) or raw != ROWS[position]:
        return "rejected", "sequence"
    visible = (1, 10, 12, 12)[position] * MS
    if visible < floor:
        return "rejected", "visibility_order"
    return EVENTS[position], "row"


def probes():
    # The first B row arrives after an old and two foreign copies, plus
    # a legacy row with no origin. All carry the same batch and timestamps.
    yield "old", prefix(A) + ROWS[0], 0, 0
    yield "other_clock", prefix((7, 11, 2)) + ROWS[0], 0, 0
    yield "other_source", prefix((8, 12, 2)) + ROWS[0], 0, 0
    yield "missing", ROWS[0], 0, 0
    yield "new", prefix(B) + ROWS[0], 0, 0
    yield "duplicate", prefix(B) + ROWS[0], 1, MS
    yield "gap", prefix(B) + b"RN1 lab 3 7 3000000 4000000 93\n", 1, MS
    yield "late", prefix(B) + ROWS[1], 1, 9*MS
    yield "third", prefix(B) + ROWS[2], 2, 10*MS
    yield "tie", prefix(B) + ROWS[3], 3, 12*MS


def history_reference(key, held, raw, proof, at):
    """A separate manual selector for this exact, independently specified recording."""
    if raw != ARCHIVE:
        return "rejected", "archive", None
    if key is None or proof is None or held is None:
        return "unknown", "evidence_missing", None
    if proof != seal(key) or held != pin(key):
        return "rejected", "evidence_mismatch", None
    if at is None:
        return "unknown", "time_missing", None
    if at > 12*MS:
        return "unknown", "outside_recording", None
    # Piecewise projection from the fixed schedule, independently of the RN1 parser.
    if at < MS:
        return "unknown", "not_visible", None
    if at < 8*MS:
        return "history", "eligible_then", 1
    if at < 10*MS:
        return "history", "expired_then", 1
    if at < 12*MS:
        return "history", "expired_then", 2
    return "history", "eligible_then", 4


def reviews():
    for key in (A, B):
        for at, *_ in AS_OF:
            yield f"{key[2]}@{at}", key, pin(key), ARCHIVE, seal(key), at
    yield "untagged", None, None, ARCHIVE, None, MS
    yield "missing_pin", B, None, ARCHIVE, seal(B), MS
    yield "missing_seal", B, pin(B), ARCHIVE, None, MS
    yield "missing_time", B, pin(B), ARCHIVE, seal(B), None
    yield "old_seal", B, pin(B), ARCHIVE, seal(A), MS
    yield "old_pin", B, pin(A), ARCHIVE, seal(B), MS
    yield "old_selection", A, pin(B), ARCHIVE, seal(B), MS
    yield "wrong_clock", (7, 11, 2), pin(B), ARCHIVE, seal(B), MS
    yield "wrong_source", (8, 12, 2), pin(B), ARCHIVE, seal(B), MS
    yield "truncated", B, pin(B), ARCHIVE[:-1], seal(B), MS
    yield "trailing", B, pin(B), ARCHIVE+b"\n", seal(B), MS
    # An intact footer is not enough to allow reversed sequence order.
    body = ROWS[1] + ROWS[0] + ROWS[2] + ROWS[3]
    shuffled = b"RN1-HISTORY\n" + body + b"END " + sha256(body).hexdigest().encode() + b"\n"
    yield "wrong_order", B, pin(B), shuffled, seal(B), MS
