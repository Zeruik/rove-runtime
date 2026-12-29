# SPDX-License-Identifier: MIT
"""Optional evidence v1 for small trusted, quiescent RN1 sessions."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import stat
from . import receipt_journal as journal
from . import receipt_witness as witness
from .observation_receipts import check, report
from .rove_node import history, Intent

VERSION = 1
__all__ = ["VERSION","Scope","Snapshot","checkpoint","save","load","query"]

Snapshot = witness.Snapshot
checkpoint = witness.checkpoint


@dataclass(frozen=True)
class Scope:
    body: str
    session: str
    readers: tuple  # ordered (name, RN1 kind) pairs, never used as filesystem paths

    def __post_init__(self):
        check(type(self.readers) is tuple and 1 <= len(self.readers) <= 16, "reader_count")
        check(all(type(x) is tuple and len(x)==2 and type(x[0]) is str and
                  x[0].isidentifier() and len(x[0]) <= 48 and type(x[1]) is int and
                  x[1] in (1,2) for x in self.readers), "reader_spec")
        check(len(dict(self.readers))==len(self.readers), "duplicate_reader")
        for token,size in ((self.body,64),(self.session,32)):
            check(type(token) is str and len(token)==size and
                  all(c in "0123456789abcdef" for c in token), "scope_token")

    def binding(self, reader):
        check(reader in dict(self.readers), "unknown_reader")
        return self.body,self.session,reader,dict(self.readers)[reader]

    def manifest(self, raw):
        return journal.encode(dict(version=VERSION,formats=["RN1","RDR1","RDJ1","RDW1"],
                                   body=self.body,file=sha256(raw).hexdigest(),
                                   session=self.session,readers=self.readers))


def query(raw, scope, reader, *, snapshot=None, sent=None, same_disk=None,
          independent=None, replica=None, seq=None):
    """Offline join. Witness agreement never turns local facts into current facts."""
    binding = scope.binding(reader)
    if snapshot is None:
        check(all(x is None for x in (same_disk,independent,replica,sent)), "orphan_evidence")
        state = report(raw,*binding,[])
        seen = dict(local="absent",current="unknown",retry=False,at_checkpoint="unknown",
                    same_disk="missing",independent="missing",replica="missing")
    else:
        check(type(snapshot) is Snapshot and (replica is None or type(replica) is Snapshot),
              "invalid_snapshot")
        state = journal.recover_bytes(snapshot.data,snapshot.marks,raw,binding,sent)
        seen = witness.assess(snapshot,raw,binding,same_disk=same_disk,
                              independent=independent,replica=replica)
    check(seq is None or (type(seq) is int and seq in state["facts"]), "unknown_sequence")
    rows = []
    for item in history(raw.splitlines(keepends=True)):
        n = item["seq"]
        if item["kind"] != binding[3] or (seq is not None and n != seq):
            continue
        fact = state["facts"][n].copy()
        fact["history"] = "reported" if fact["history"] else "unknown"
        fact.setdefault("send","unknown")
        rows.append(dict(observation=item,sourceExpired=item["visible"]-item["capture"]>=Intent().age,
                         local=fact))
    return dict(version=VERSION, archive=dict(schema="RN1",file=state["file"],body=state["body"],
                                             clock="sim_ns"),binding=state["binding"],
                terminal=state["terminal"],gaps=state["gaps"],witness=seen,
                ignoredTailBytes=state.get("ignored_tail_bytes",0),rows=rows)


def _regular(path, limit):
    info = path.lstat()
    check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and
          not getattr(info,"st_file_attributes",0) & 1024, "regular_file_required")
    with path.open("rb") as f:
        b = f.read(limit+1)
    check(len(b)<=limit,"file_limit")
    return b


def _directory(path):
    info = path.lstat()
    check(stat.S_ISDIR(info.st_mode) and not getattr(info,"st_file_attributes",0) & 1024,
          "directory_required")


def _create(path, data):
    with path.open("xb") as f:
        journal.sync(f,data)


def save(root, raw, scope, logs):
    """Post-run export of original RDR1 packets. Fresh destination, manifest last."""
    check(type(logs) is dict and set(logs)==set(dict(scope.readers)), "reader_set")
    for name,_ in scope.readers:
        report(raw,*scope.binding(name),logs[name])
    root = Path(root)
    root.mkdir()
    _create(root/"archive.rn1",raw)
    for i,(name,_) in enumerate(scope.readers):
        directory = root/str(i)
        directory.mkdir()
        binding = scope.binding(name)
        writer = journal.Writer(directory,raw,binding)
        try:
            for packet in logs[name]:
                writer.append(packet)
        finally:
            writer.close()
        _create(directory/"progress",checkpoint(Snapshot.read(directory),raw,binding))
    _create(root/"manifest.json",scope.manifest(raw))


def load(root, scope, reader, *, seq=None, independent=None, replica=None):
    """Check externally expected bindings before reading a selected slot."""
    root = Path(root)
    _directory(root)
    raw = _regular(root/"archive.rn1",262144)
    check(_regular(root/"manifest.json",16384)==scope.manifest(raw), "version_or_scope_mismatch")
    slot = root/str(scope.readers.index((reader,scope.binding(reader)[3])))
    _directory(slot)
    snap = Snapshot(_regular(slot/"events",journal.LIMIT),_regular(slot/"marks",journal.LIMIT))
    try:
        disk = _regular(slot/"progress",4096)
    except FileNotFoundError:
        disk = None
    return query(raw,scope,reader,snapshot=snap,same_disk=disk,seq=seq,
                 independent=independent,replica=replica)
