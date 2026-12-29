# SPDX-License-Identifier: MIT
"""RDJ1. Single-use local event log. Recover a verified prefix without resuming."""
import hashlib
import json
import os
import struct
from contextlib import ExitStack
from .observation_receipts import check, report, same

MARK = struct.Struct(">I32s")
LIMIT = 1 << 20


def encode(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",",":"), allow_nan=False)+"\n").encode()


def sync(f, data):
    if f.write(data) != len(data):
        raise OSError("short_write")
    f.flush()
    os.fsync(f.fileno())


def header(binding):
    return encode(["RDJ1",*binding])


class Writer:
    """Exclusive creation only. Any failure poisons this writer."""
    def __init__(self, root, raw, binding):
        self.raw, self.binding = raw, tuple(binding)
        self.events = []
        self.stack = ExitStack()
        self.closed = True
        report(raw,*self.binding,[])
        try:
            self.data = self.stack.enter_context((root/"events").open("xb"))
            self.marks = self.stack.enter_context((root/"marks").open("xb"))
            self._write(header(self.binding))
            self.closed = False
        except BaseException:
            self.stack.close()
            raise

    def _write(self, frame):
        check(self.data.tell()+len(frame) <= LIMIT, "log_full")
        sync(self.data,frame)
        sync(self.marks,MARK.pack(self.data.tell(),hashlib.sha256(frame).digest()))

    def append(self, packet):
        check(not self.closed,"closed")
        try:
            frame = encode(packet)
            events = self.events+[json.loads(frame)]
            report(self.raw,*self.binding,events)
            self._write(frame)
            self.events = events
        except BaseException:
            self.close()
            raise

    def close(self):
        self.closed = True
        self.stack.close()


def recover(root, raw, binding, sent):
    """Cold read only. sent is independent evidence, not an acknowledgement."""
    with (root/"events").open("rb") as data, (root/"marks").open("rb") as marks:
        blob, index = data.read(LIMIT+1), marks.read(LIMIT+1)
    return recover_bytes(blob,index,raw,binding,sent)


def recover_bytes(blob, index, raw, binding, sent):
    """Validate one immutable capture. Never reread files during comparison."""
    body,session,reader,kind = binding
    check(type(blob) is bytes and type(index) is bytes, "invalid_snapshot")
    check(max(len(blob),len(index)) <= LIMIT, "log_full")
    check(len(index) >= MARK.size and len(index)%MARK.size == 0, "truncated_marker")
    offset = 0
    events = []
    for end,digest in MARK.iter_unpack(index):
        check(offset < end <= len(blob), "truncated_data")
        frame = blob[offset:end]
        check(hashlib.sha256(frame).digest() == digest, "damaged_frame")
        if not offset:
            check(frame == header(binding), "binding_mismatch")
        else:
            packet = json.loads(frame)
            check(frame == encode(packet), "invalid_frame")
            events.append(packet)
        offset = end
    # Entirely independent sender evidence may be absent after a failed write.
    out = report(raw,body,session,reader,kind,events)
    if sent is not None:
        check(type(sent) is list and all(type(e) is dict and e.get("schema") == "RFM1"
                                         for e in sent), "invalid_sender")
        report(raw,body,session,reader,kind,[[0,e] for e in sent])
        observed = [e for _,e in events if e["schema"] == "RFM1"]
        check(same(observed,sent[:len(observed)]), "sender_mismatch")
    known = {e["seq"] for e in sent or [] if e["event"] == "observation"}
    for seq,fact in out["facts"].items():
        fact["send"] = "pipe_write" if seq in known else "unknown"
    out.update(committed=len(events), ignored_tail_bytes=len(blob)-offset)
    return out
