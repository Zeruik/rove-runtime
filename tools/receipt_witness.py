# SPDX-License-Identifier: MIT
"""RDW1: offline comparison only. Trust and freshness must come from the caller."""
from dataclasses import dataclass
from hashlib import sha256
import struct
from . import receipt_journal as j

STAMP = struct.Struct(">4s32sI32s")


@dataclass(frozen=True)
class Snapshot:
    data: bytes
    marks: bytes

    @classmethod
    def read(cls, root):
        # Quiescent files only. No assumption of atomic multi-file reads.
        with (root/"events").open("rb") as a, (root/"marks").open("rb") as b:
            return cls(a.read(j.LIMIT+1), b.read(j.LIMIT+1))

    def validate(self, raw, scope):
        return j.recover_bytes(self.data,self.marks,raw,scope,None)


def _stamp(marks, scope):
    # The RDJ1 marks include the header, offsets and each individual frame digest.
    return STAMP.pack(b"RDW1",sha256(j.header(scope)).digest(),len(marks)//j.MARK.size-1,
                      sha256(marks).digest())


def checkpoint(snap, raw, scope):
    state = snap.validate(raw,scope)
    j.check(not state["ignored_tail_bytes"], "uncommitted_tail")
    return _stamp(snap.marks,scope)


def compare_stamp(local, stamp, scope):
    if stamp is None:
        return "missing"
    if type(stamp) is not bytes or len(stamp) != STAMP.size:
        return "invalid"
    version, identity, count, digest = STAMP.unpack(stamp)
    if version != b"RDW1" or (count+1)*j.MARK.size > j.LIMIT:
        return "invalid"
    if identity != sha256(j.header(scope)).digest():
        return "wrong_scope"
    size = (count+1)*j.MARK.size
    if size > len(local.marks):
        return "shorter_than_reference"
    if sha256(local.marks[:size]).digest() != digest:
        return "conflict"
    return "equal" if size == len(local.marks) else "extension_unwitnessed"


def assess(local, raw, scope, *, same_disk=None, independent=None, replica=None):
    """Compare a cold snapshot to optional references. Never infer current state."""
    out = dict(current="unknown", retry=False, at_checkpoint="unknown",
               same_disk="unchecked", independent="unchecked", replica="unchecked")
    try:
        state = local.validate(raw,scope)
    except ValueError as exc:
        return dict(out, local="invalid", reason=str(exc))
    out.update(local="uncommitted_tail" if state["ignored_tail_bytes"] else "consistent",
               observed_events=state["committed"], observed_terminal=state["terminal"],
               same_disk=compare_stamp(local,same_disk,scope),
               independent=compare_stamp(local,independent,scope))
    if replica is None:
        out["replica"] = "missing"
    else:
        try:
            reference = checkpoint(replica,raw,scope)
        except ValueError:
            out["replica"] = "invalid"
        else:
            relation = compare_stamp(local,reference,scope)
            if relation == "shorter_than_reference":
                relation = "older_prefix" if replica.marks.startswith(local.marks) else "conflict"
            out["replica"] = relation
    refs = {out["independent"],out["replica"]} - {"missing"}
    if refs == {"equal"} and out["local"] == "consistent":
        out["at_checkpoint"] = "matching_committed_events"
    elif refs and refs != {"equal"}:
        out["at_checkpoint"] = "unresolved"
    return out
