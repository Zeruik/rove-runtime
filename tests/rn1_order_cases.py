# SPDX-License-Identifier: MIT
"""RN1 source order v1. Fixed expectations independent of the C++ writer."""
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX = 2**63 - 1
OLD = "09c832464e2534692037bc7771a46ce6de84ca2775bb7f7b9e5438b199052305"
NORMAL = "655cf51caf96b925918458c039bd257a95855134f4b0ead0998e32bab1b13e29"
BEFORE = (b"RN1 lab 3 1 100 105 41\n"
          b"RN1 lab 1 1 100 108 20000\n"
          b"RN1 lab 3 2 101 106 42\n")
CLOCK_ERROR = "closed or clock regression, start a new session"

# (kind, capture_ns, visible_ns, value, expected per-kind sequence OR no-row reason).
# The reader, never the producer, decides whether an accepted row is fresh.
CASES = {
    "old": [
        (3, 0, 1000000, 41, 1),
        (3, 10000000, 18000000, 42, 2),
        (3, 20000000, 22000000, 43, 3),
    ],
    "same_kind": [
        (3, 100, 105, 41, 1),
        (3, 100, 120, 42, "capture_order"),
        (3, 99, 121, 43, "capture_order"),
        (3, 102, 104, 44, "visibility_order"),
        (3, 101, 105, 45, 2),  # refusals must not consume sequence or either clock
    ],
    "interleaved": [
        (3, 100, 105, 41, 1),
        (1, 100, 108, 20000, 1),
        (3, 101, 106, 42, "visibility_order"),
        (2, 90, 108, 45000, 1),  # capture is not a global watermark
        (3, 102, 108, 43, 2),
        (1, 100, 109, 20001, "capture_order"),
        (2, 91, 107, 45001, "visibility_order"),
        (1, 101, 108, 20002, 2),
    ],
    "unknown_and_range": [
        (3, None, 100, 11, "unknown_time"),
        (3, 101, None, 12, "unknown_time"),
        (3, None, None, 13, "unknown_time"),
        (3, -1, 10, 17, "invalid_time"),
        (3, 1, -1, 18, "invalid_time"),
        (3, 8, 7, 14, "invalid_time"),
        (3, 0, MAX + 1, 15, "invalid_time"),
        (3, MAX + 1, MAX + 1, 16, "invalid_time"),
        (3, 0, 10, -1, "invalid_value"),
        (3, 0, 0, 0, 1),
        (3, 0, 0, 1, "capture_order"),
        (3, 1, 8000000, 2, 2),   # 1 ns before expiry
        (3, 2, 8000002, 3, 3),   # exactly at expiry
        (3, 3, 8000004, 4, 4),   # 1 ns after expiry
        (3, MAX, MAX, 2147483647, 5),
    ],
}


def normal():
    # Original offline RN1 workload. Verify independently against its published raw digest.
    rows = []
    for i in range(60):
        capture = i * 10000000
        visible = capture + (9000000 if i in (20, 40) else 1000000)
        rows.append((1, capture, visible, 20000 + 10*i + 2000*(i >= 30), i+1))
        if i % 2 == 0:
            rows.append((2, capture, visible, 40000 + 100*(i % 8), i//2+1))
        if i % 10 == 0:
            rows.append((3, capture, visible, i//10, i//10+1))
    return rows


def raw(rows):
    return b"".join(f"RN1 lab {k} {seq} {c} {v} {value}\n".encode("ascii")
                    for k, c, v, value, seq in rows if isinstance(seq, int))


def seal(data):
    return b"RN1-HISTORY\n" + data + b"END " + sha256(data).hexdigest().encode() + b"\n"


def historical():
    # The old tutorial used temporary files. Recover bytes from its archived ASCII rows.
    record = (ROOT / "evidence/first-batch-debian.json").read_bytes()
    if sha256(record).hexdigest() != "2ea8626114c066ba55401c8ce95b1304b85dc68d4c1308a646b0800e65f33f6d":
        raise ValueError("old evidence changed")
    prior = json.loads(record)
    if len(prior["kits"]) != 2:
        raise ValueError("old kit count")
    archive = seal(raw(CASES["old"]))
    for kit in prior["kits"]:
        source = "".join(s + "\n" for s in kit["raw"] if s.startswith("RN1 ")).encode("ascii")
        if seal(source) != archive or len(archive) != 172 or sha256(archive).hexdigest() != OLD:
            raise ValueError("old history changed")
    load = raw(normal())
    if len(load) != 3640 or sha256(load).hexdigest() != NORMAL:
        raise ValueError("normal bytes changed")
    return archive
