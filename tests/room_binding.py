# SPDX-License-Identifier: MIT
"""Fixed two-session RPJ1 history projection, never a live SDK session."""
from hashlib import sha256
import json
import re


def identities(seals,origin,reference,pin):
    if len(seals)!=2 or len(origin)>2048 or sha256(origin).digest()!=reference:
        raise ValueError("missing or changed origin")
    version,source,sessions=json.loads(origin)
    if (version,source)!=("RPJ1-events/1","/lab/room") or len(sessions)!=2:
        raise ValueError("origin schema")
    result=[]
    for seal,(sid,digest,changes) in zip(seals,sessions):
        if len(seal)>2048 or sha256(seal).hexdigest()!=digest:
            raise ValueError("wrong session seal")
        schema,identity,revision,head,chain,archive=json.loads(seal)
        if (schema!="RPJ1" or identity!=sid or not re.fullmatch("[a-f0-9]{32}",sid)
                or type(revision)!=int or revision!=12 or type(head)!=int or head!=2
                or not re.fullmatch("[a-f0-9]{64}",chain) or archive!=pin
                or [c[:2] for c in changes]!=[[1,1],[2,6]]):
            raise ValueError("unsupported historical version")
        result.append((schema,sid,digest,revision,head,archive))
    if result[0][1]==result[1][1]:
        raise ValueError("duplicate session")
    return result


def project(bound,records,active,state,ticket):
    # The only source of rows is the currently configured reader cache.
    if state is None or ticket is None:
        return "unknown",None
    if state!="active" or not active:
        return "unavailable",None
    if bound is None or records is None:
        return "unknown",None
    if ticket!=bound:
        return "mismatch",None
    return "history",records


def exercise(seals,origin,reference,pin):
    a,b=identities(seals,origin,reference,pin)
    for bad in (seals[::-1],[seals[0],seals[0]],[seals[0],seals[1][:-1]]):
        try:
            identities(bad,origin,reference,pin)
        except ValueError:
            continue
        raise AssertionError("wrong seal accepted")
    assert project(b,[],True,"active",a)==("mismatch",None)
    assert project(b,[],False,"active",b)==("unavailable",None)
    assert project(b,[],True,None,b)==("unknown",None)
    assert project(b,[],True,"active",b)==("history",[])
    print("RPJ1 closed histories, distinct sessions, revision/head",b[3:5])
