# SPDX-License-Identifier: MIT
"""RLC1. Two bounded RLA1 counter cuts for a trusted, fixed room session."""
from hashlib import sha256
import json
from time import perf_counter_ns
from . import receipt_journal as j
from .observation_evidence import _directory, _regular
from .observation_receipts import check

NAMES=("ordinary","lagging","humidity")
KEYS=("accepted","rejected","committed","pending","unknown","confirmed","lastAck","terminal","stop","failure")
LIMIT=2048


def key(scope):
    check(scope.readers==tuple(zip(NAMES,(1,1,2))),"reader_order")
    return sha256(j.encode([scope.body,scope.session,scope.readers])).hexdigest()


def frame(scope,status,seal=None):
    rows=[[status["readers"][name][field] for field in KEYS] for name in NAMES]
    obj=["RLC1",key(scope),status["capacity"],status["timeouts"],seal,rows]
    data=j.encode(obj)[:-1]
    return data+b" "+sha256(data).hexdigest().encode()+b"\n"


def parse(line,scope):
    check(type(line) is bytes and len(line)<=LIMIT and line.endswith(b"\n"),"partial_cut")
    data,_,digest=line[:-1].rpartition(b" ")
    check(sha256(data).hexdigest().encode()==digest,"cut_damage")
    obj=json.loads(data)
    check(j.encode(obj)==data+b"\n" and type(obj) is list and len(obj)==6,"cut_format")
    version,identity,capacity,timeouts,seal,rows=obj
    check(version=="RLC1" and identity==key(scope),"wrong_scope")
    check(type(capacity) is int and 1<=capacity<=128 and type(timeouts) is int and 0<=timeouts<2**32,
          "cut_limits")
    check(seal is None or (type(seal) is str and len(seal)==64 and
                           all(c in "0123456789abcdef" for c in seal)),"bad_seal")
    check(type(rows) is list and len(rows)==3,"slots")
    readers={}
    for name,row in zip(NAMES,rows):
        check(type(row) is list and len(row)==len(KEYS),"counter_shape")
        a,r,c,p,u,n,last,terminal,stop,failure=row
        check(all(type(x) is int and 0<=x<2**32 for x in row[:7]) and
              a==c+p+u and a<=257 and p+u<=capacity and 2*n<=c and n<=last<=128
              and bool(last)==bool(n),"accounting")
        check(terminal in ("open","end","revoked") and all(type(x) is str and len(x)<=64
              and (not x or x.isidentifier()) for x in (stop,failure)),"flags")
        check(bool(r)==bool(stop) and (not u or failure) and not (p and failure)
              and not (seal and p),"cut_state")
        readers[name]=dict(zip(KEYS,row))
    return dict(capacity=capacity,timeouts=timeouts,seal=seal,readers=readers)


def consistent(early,late):
    check(not early["seal"] and late["seal"] and early["capacity"]==late["capacity"]
          and early["timeouts"]<=late["timeouts"],"cut_order")
    for name in NAMES:
        a,b=early["readers"][name],late["readers"][name]
        check(all(a[k]==b[k] for k in ("accepted","rejected","stop"))
              and all(a[k]<=b[k] for k in ("confirmed","committed","unknown","lastAck"))
              and (not a["failure"] or a["failure"]==b["failure"])
              and (a["terminal"]=="open" or a["terminal"]==b["terminal"]),"cut_conflict")


def verify_files(root,scope,readers):
    _directory(root)
    raw=_regular(root/"archive.rn1",262144)
    hashes=[sha256(raw).hexdigest()]
    for name in NAMES:
        slot=root/name
        _directory(slot)
        data=_regular(slot/"events",131072)
        marks=_regular(slot/"marks",131072)
        state=j.recover_bytes(data,marks,raw,scope.binding(name),None)
        r=readers[name]
        confirmed=[k for k,v in state["facts"].items() if v["processing"]=="confirmed"]
        check(state["committed"]==r["committed"] and state["terminal"]==("unsealed" if r["terminal"]=="open" else r["terminal"])
              and len(confirmed)==r["confirmed"] and max(confirmed,default=0)==r["lastAck"]
              and (not state["ignored_tail_bytes"] or r["failure"]),"journal_conflict")
        hashes.extend([sha256(data).hexdigest(),sha256(marks).hexdigest()])
    return sha256(j.encode(hashes)).hexdigest()


class Cuts:
    """Call after the last offer and then after joining. One owner, no automatic retries."""
    def __init__(self,root,scope):
        self.root,self.scope=root,scope
        self.early=None
        self.finished=False
        self.cost=[]

    def _write(self,f,data):
        start=perf_counter_ns()
        j.sync(f,data)
        self.cost.append(dict(bytes=len(data),syncNs=perf_counter_ns()-start))

    def offered(self,status):
        check(self.early is None and status["version"]=="RLA1","already_started")
        data=frame(self.scope,status)
        self.early=parse(data,self.scope)
        _directory(self.root)
        with (self.root/"counts").open("xb") as f:
            self._write(f,data)
        return data

    def joined(self,status):
        check(self.early is not None and not self.finished and status["version"]=="RLA1"
              and status["closing"] and status["joined"],"not_joined")
        self.finished=True
        digest=verify_files(self.root,self.scope,status["readers"])
        data=frame(self.scope,status,digest)
        consistent(self.early,parse(data,self.scope))
        path=self.root/"counts"
        original=_regular(path,LIMIT)
        check(parse(original,self.scope)==self.early,"changed_cut")
        with path.open("r+b") as f:
            f.seek(0,2)
            check(f.tell()==len(original),"changed_cut")
            self._write(f,data)
        return data


def inspect(root,scope,retained=None):
    """Cold, read-only comparison. No conclusion about latest progress or work effects."""
    out=dict(version="RLC1",current="unknown",retry=False,local="missing",reference="missing",
             offered=None,joined=None)
    _directory(root)
    local=None
    early=None
    try:
        data=_regular(root/"counts",2*LIMIT)
        lines=data.splitlines(keepends=True)
        check(1<=len(lines)<=2,"cut_count")
        early=parse(lines[0],scope)
        check(early["seal"] is None,"missing_first")
        out["offered"]=early
        out["local"]="prefix"
        if len(lines)==2:
            candidate=parse(lines[1],scope)
            consistent(early,candidate)
            local=candidate
            out["local"]="pair"
    except FileNotFoundError:
        pass
    except (ValueError,OSError,RecursionError):
        out["local"]="invalid"
    if retained is not None:
        try:
            ref=parse(retained,scope)
        except (ValueError,RecursionError):
            return dict(out,reference="invalid")
        if not ref["seal"]:
            out["reference"]="prefix"
            out["retainedPrefix"]=ref
            if early and early!=ref:
                out["reference"]="conflict"
            return out
        if local and local!=ref:
            return dict(out,reference="conflict")
        if early:
            try:
                consistent(early,ref)
            except ValueError:
                return dict(out,reference="conflict")
        out["reference"]="matching_pair" if local else "retained_only"
        local=ref
    if local:
        try:
            check(local["seal"]==verify_files(root,scope,local["readers"]),"seal_mismatch")
        except (ValueError,OSError,RecursionError):
            return dict(out,files="unverified")
        out.update(files="matched_cut",joined=local)
    return out
