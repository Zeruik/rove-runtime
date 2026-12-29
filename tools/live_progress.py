# SPDX-License-Identifier: MIT
"""RLP1. Bounded provisional evidence for trusted initial room readers."""
from contextlib import ExitStack
from dataclasses import dataclass, replace
from hashlib import sha256
import json
import stat
from . import receipt_journal as j
from .observation_evidence import Scope, Snapshot, query
from .observation_receipts import check, same
from .rove_node import Intent, FIELDS

MAX_ROWS = 128
MAX_BYTES = 131072
FRAME = 2048


@dataclass(frozen=True)
class View:
    binding: tuple
    version: str = "RLP1"
    revision: int = 0
    through: int = 0
    delivered: int = 0
    confirmed: int = 0
    last_ack: int = 0
    expired: int = 0
    gaps: int = 0
    pending: int = 0
    at: int = 0
    elapsed_ns: int = 0
    phase: str = "open"
    archive: str = "unverified"
    current: str = "unknown"
    retry: bool = False

    @property
    def unknown_processing(self):
        return self.delivered - self.confirmed


def initial(binding):
    body,session,name,kind = binding
    Scope(body,session,((name,kind),))
    return View(tuple(binding))


def advance(v,packet):
    check(v.phase=="open","terminal")
    check(type(packet) is list and len(packet)==2,"packet")
    ns,e = packet
    check(type(ns) is int and v.elapsed_ns<=ns<2**63 and type(e) is dict,"clock")
    body,session,name,kind = v.binding
    base = dict(session=session,reader=name,generation=1,kind=kind)
    op = e.get("event")
    state = replace(v,revision=v.revision+1,elapsed_ns=ns,pending=0)
    if op=="processed":
        check(v.pending and same(e,dict(base,schema="RDR1",event=op,seq=v.pending)),"unmatched_ack")
        return replace(state,confirmed=v.confirmed+1,last_ack=v.pending)
    at = e.get("at")
    check(type(at) is int and v.at<=at<2**63,"sim_clock")
    state = replace(state,at=at)
    base.update(schema="RFM1",event=op,at=at)
    if op=="revoked":
        check(same(e,dict(base,cursor=v.through,through=v.through,missing={})),"revoke")
        return replace(state,phase=op)
    if op=="end":
        check(same(e,dict(base,through=v.through,sha256=body)),"end")
        return replace(state,phase=op)
    n = v.through+1
    check(n<=MAX_ROWS,"row_limit")
    if op=="gap":
        last,causes = e.get("last"),e.get("causes")
        check(type(last) is int and n<=last<=MAX_ROWS and type(causes) is dict
              and set(causes)<={"overflow","paused","closed"}
              and all(type(x) is int and x>0 for x in causes.values())
              and sum(causes.values())==last-n+1
              and same(e,dict(base,first=n,last=last,causes=causes)),"gap")
        return replace(state,through=last,gaps=v.gaps+last-n+1)
    if op=="expired":
        reason=e.get("reason")
        check(reason in ("source_late","queue_age") and same(e,dict(base,seq=n,reason=reason)),"expiry")
        return replace(state,through=n,expired=v.expired+1)
    row=e.get("row")
    check(op=="observation" and type(row) is dict and same(e,dict(base,seq=n,row=row)),"handoff")
    t,s,x = (row.get(key) for key in ("capture","visible","value"))
    unit,low,high = FIELDS[kind]
    check(all(type(a) is int for a in (t,s,x)) and 0<=t<=s<=at and at-t<Intent().age and low<=x<=high
          and same(row,dict(schema="RN1",source="lab",event="measurement",kind=kind,seq=n,
                            capture=t,visible=s,value=x,unit=unit,at=s)),"measurement")
    return replace(state,through=n,delivered=v.delivered+1,pending=n)


class Progress:
    """One owner. Readers see only immutable views. No background dispatch."""
    def __init__(self,binding,folder=None,*,budget=MAX_BYTES):
        check(type(budget) is int and 256<=budget<=MAX_BYTES,"budget")
        self._view = initial(binding)
        self._files = ExitStack()
        self._budget = budget
        self.used = 0
        self.failed = False
        self.closed = False
        self._data = None
        if folder is not None:
            folder.mkdir()
            try:
                self._data = self._files.enter_context((folder/"events").open("xb"))
                self._marks = self._files.enter_context((folder/"marks").open("xb"))
                self._store(j.header(self._view.binding))
            except BaseException:
                self.close()
                raise

    def _store(self,frame):
        check(self.used+len(frame)+j.MARK.size<=self._budget,"byte_limit")
        j.sync(self._data,frame)
        j.sync(self._marks,j.MARK.pack(self._data.tell(),sha256(frame).digest()))
        self.used += len(frame)+j.MARK.size

    def read(self):
        check(not self.failed,"writer_failed")
        return self._view

    def push(self,packet):
        check(not self.closed,"closed")
        try:
            frame=j.encode(packet)
            check(len(frame)<=FRAME,"frame_limit")
            updated=advance(self._view,json.loads(frame))
            if self._data is not None:
                self._store(frame)
            self._view=updated
            return updated
        except BaseException:
            self.failed=True
            self.close()
            raise

    def close(self):
        self.closed=True
        self._files.close()


@dataclass(frozen=True)
class Prefix:
    view: View
    snapshot: Snapshot
    trailing: int

    def finish(self,raw):
        check(self.view.phase in ("end","revoked") and not self.trailing,"incomplete")
        body,session,name,kind=self.view.binding
        result=query(raw,Scope(body,session,((name,kind),)),name,snapshot=self.snapshot)
        check(result["terminal"]==self.view.phase and
              result["witness"]["observed_events"]==self.view.revision,"final_mismatch")
        return result


def _read(path):
    info=path.lstat()
    check(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and
          not getattr(info,"st_file_attributes",0)&1024,"regular_file")
    with path.open("rb") as stream:
        return stream.read(MAX_BYTES+1)


def poll(folder,binding,*,previous=None):
    """Read marks first, then data. Return the observed prefix, never a latest guarantee."""
    info=folder.lstat()
    check(stat.S_ISDIR(info.st_mode) and not getattr(info,"st_file_attributes",0)&1024,"directory")
    marks=_read(folder/"marks")
    data=_read(folder/"events")
    check(len(marks)+len(data)<=MAX_BYTES,"byte_limit")
    check(len(marks)>=j.MARK.size and len(marks)%j.MARK.size==0,"partial_marker")
    check(len(marks)//j.MARK.size<=2*MAX_ROWS+2,"event_limit")
    view=initial(binding)
    if previous is not None:
        check(previous.view.binding==view.binding and marks.startswith(previous.snapshot.marks),"prefix_changed")
    offset=0
    for end,digest in j.MARK.iter_unpack(marks):
        check(offset<end<=len(data) and end-offset<=FRAME,"truncated_frame")
        frame=data[offset:end]
        check(sha256(frame).digest()==digest,"damaged_frame")
        if not offset:
            check(frame==j.header(view.binding),"session_mismatch")
        else:
            packet=json.loads(frame)
            check(j.encode(packet)==frame,"noncanonical")
            view=advance(view,packet)
        offset=end
    return Prefix(view,Snapshot(data[:offset],marks),len(data)-offset)
