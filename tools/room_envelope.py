# SPDX-License-Identifier: MIT
"""ROE1. Fixed-width replay identity for a trusted synthetic room. No ROS dependency."""
from dataclasses import dataclass
from hashlib import sha256
import struct
from zlib import crc32
from .rove_node import history

PIN="820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
BODY=struct.Struct(">4s16s16s32sBIBQQQi")
CRC=struct.Struct(">I")
SIZE=BODY.size+CRC.size


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def identity(token):
    require(type(token) is str and len(token)==32 and
            all(c in "0123456789abcdef" for c in token),"identity")
    return bytes.fromhex(token)


@dataclass(frozen=True)
class Record:
    publisher: int
    generation: int
    kind: int
    sequence: int
    capture: int
    visible: int
    value: int


class Archive:
    """Pin this specific history, clock domain and sequence space before reading."""
    def __init__(self,raw,session,replay):
        require(type(raw) is bytes and len(raw)==389 and sha256(raw).hexdigest()==PIN,"archive")
        self.session=identity(session)
        self.replay=identity(replay)
        require(self.session!=self.replay,"scope")
        self.rows=tuple((r["kind"],r["seq"],r["capture"],r["visible"],r["value"])
                        for r in history(raw.splitlines(keepends=True)))
        self.lines=tuple(raw.splitlines(keepends=True)[1:-1])

    def packet(self,publisher,generation,index):
        require(type(publisher) is int and publisher in (1,2),"publisher")
        require(type(generation) is int and 0<generation<2**32,"generation")
        require(type(index) is int and 0<=index<len(self.rows),"index")
        body=BODY.pack(b"ROE1",self.session,self.replay,bytes.fromhex(PIN),
                       publisher,generation,*self.rows[index])
        return body+CRC.pack(crc32(body))

    def decode(self,data):
        require(type(data) is bytes and len(data)==SIZE,"width")
        body=data[:BODY.size]
        require(CRC.unpack_from(data,BODY.size)[0]==crc32(body),"damage")
        magic,session,replay,digest,publisher,generation,*row=BODY.unpack(body)
        require(magic==b"ROE1","version")
        require((session,replay,digest)==(self.session,self.replay,bytes.fromhex(PIN)),"scope")
        require(publisher in (1,2) and generation>0,"publisher")
        require(tuple(row) in self.rows,"history")
        return Record(publisher,generation,*row)


class Receiver:
    """Single owner. A closed or cancelled admission can never become a match."""
    def __init__(self,archive):
        self.archive=archive
        self.generation={1:1,2:1}
        self.index=-1
        self.states=None

    def begin(self):
        require(self.states is None and self.index+1<len(self.archive.rows),"window")
        self.index+=1
        self.states={1:"pending",2:"pending"}

    def cancel(self,publisher):
        require(type(publisher) is int and publisher in self.generation,"publisher")
        require(self.states is not None and self.states[publisher]=="pending","not_pending")
        self.states[publisher]="cancelled_unknown"

    def reconnect(self,publisher):
        require(type(publisher) is int and publisher in self.generation,"publisher")
        require(self.states is None and self.index>=0,"close_first")
        self.generation[publisher]+=1

    def accept(self,data):
        record=self.archive.decode(data)
        p=record.publisher
        if record.generation!=self.generation[p]:
            return "wrong_generation"
        if self.states is None:
            return "closed"
        if (record.kind,record.sequence)!=self.archive.rows[self.index][:2]:
            return "wrong_record"
        if self.states[p]=="history_match":
            return "duplicate"
        if self.states[p]=="pending":
            self.states[p]="history_match"
        return self.states[p]

    def finish(self):
        require(self.states is not None,"closed")
        result=tuple("unresolved_unknown" if s=="pending" else s for s in self.states.values())
        self.states=None
        return result
