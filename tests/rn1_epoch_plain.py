# SPDX-License-Identifier: MIT
"""An explicit application over the ordinary RN1 API, for the fixed batch trace.
No candidate imports. No look-ahead or expected values determine eligibility."""
from hashlib import sha256
import io

from tools import rove_node as rn


def prefix(key):
    return b"RNE1 " + b" ".join(str(i).encode() for i in key) + b" "


class Explicit:
    def __init__(self, key):
        self.prefix = prefix(key)
        self.node = rn.Node({3: rn.Intent(age=8000000)})
        self.buffer = io.BytesIO()
        self.recorder = rn.Recorder(self.buffer)
        self.count = 0

    def receive(self, packet):
        if packet.startswith(b"RN1 "):
            return "unknown", "origin_missing"
        if not packet.startswith(self.prefix):
            return "rejected", "wrong_origin"
        line = packet[len(self.prefix):]
        m = rn.decode(line)
        if m["seq"] != self.count + 1:
            return "rejected", "sequence"
        if m["visible"] < self.node.now:
            self.node.close()
            return "rejected", "visibility_order"
        event, = self.node.feed(line)
        self.count += 1
        self.recorder.append(line)
        return event["event"], "row"

    def finish(self):
        if self.node.closed or self.count != 4:
            raise ValueError("no complete history")
        self.node.close()
        self.recorder.finish()
        data = self.buffer.getvalue()
        meta = self.prefix + f"H {self.count} {self.node.now} {sha256(data).hexdigest()}\n".encode()
        return data, meta, sha256(meta).hexdigest()


def inspect(key, held, data, seal, at):
    try:
        rows = list(rn.history(io.BytesIO(data)))
    except ValueError:
        return "rejected", "archive", None
    if key is None or held is None or seal is None:
        return "unknown", "evidence_missing", None
    # Counts, key, agreed local closure, full byte identity and held seal pin.
    expected = prefix(key) + b"H 4 12000000 " + sha256(data).hexdigest().encode() + b"\n"
    if len(rows) != 4 or seal != expected or sha256(seal).hexdigest() != held:
        return "rejected", "evidence_mismatch", None
    if at is None:
        return "unknown", "time_missing", None
    if at > 12000000:
        return "unknown", "outside_recording", None
    answer = "unknown", "not_visible", None
    for row in rows:
        if row["kind"] == 3 and row["visible"] <= at:
            reason = "expired_then" if at >= row["capture"] + 8000000 else "eligible_then"
            answer = "history", reason, row["seq"]
    return answer
