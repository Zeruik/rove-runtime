# SPDX-License-Identifier: MIT
"""Optional local provenance for the two sealed room histories. No ROS imports."""
from hashlib import sha256
from itertools import permutations
import json
import re


def pack(value):
    return json.dumps(value,separators=(",",":"),sort_keys=True,allow_nan=False).encode("ascii")


def export(histories,project):
    # Input is the two independently pin-checked inspect results, never ROS payloads.
    if len(histories)!=2:
        raise ValueError("session count")
    rows=[]
    for h in histories:
        if (h["schema"],h["scope"],h["source"],h["status"])!=(
                "RPJ1","closed_history","/lab/room","complete") or h["current"] is not False:
            raise ValueError("scope")
        if not re.fullmatch("[0-9a-f]{32}",h["session"]) or not re.fullmatch("[0-9a-f]{64}",h["pin"]):
            raise ValueError("identity")
        events=h["events"]
        projected=project(events)
        changes=[[e["index"],e["revision"],payload] for e,payload in zip(events,projected)]
        if pack([c[:2] for c in changes])!=b"[[1,1],[2,6]]":
            raise ValueError("versions")
        rows.append([h["session"],h["pin"],changes])
    if any(rows[0][i]==rows[1][i] for i in (0,1)):
        raise ValueError("repeated session or pin")
    return pack(["RPJ1-events/1","/lab/room",rows])


def review(received,body=None,reference=None):
    result=dict(localRecords=None,receiptSession="unknown",originalVisibility="unknown",
                reconnect="unknown",retry=False)
    if body is None or reference is None:
        return dict(result,status="missing")
    if len(body)>2048 or sha256(body).digest()!=reference:
        return dict(result,status="mismatch")
    # Reference is supplied by the trusted fixed exporter, never derived on receipt.
    version,source,rows=json.loads(body)
    if version!="RPJ1-events/1" or source!="/lab/room" or len(rows)!=2:
        return dict(result,status="unsupported")
    records={(sid,index,rev):pack(payload) for sid,_,batch in rows for index,rev,payload in batch}
    if len(records)!=4:
        return dict(result,status="invalid")
    result["localRecords"]=len(records)
    if len(received)!=4:
        return dict(result,status="count_mismatch")
    inputs=list(map(pack,received))
    # Count compatible bijections under a hypothetical lossless single replay.
    possible=sum([records[k] for k in order]==inputs for order in permutations(records))
    return dict(result,status="ambiguous" if possible else "inconsistent",bijections=possible)


def exercise(received,body,reference):
    plain=review(received)
    enriched=review(received,body,reference)
    if (plain["localRecords"] is not None or enriched.get("bijections")!=4
            or review(received[::-1],body,reference)!=enriched
            or review(received,body,None)["status"]!="missing"
            or review(received,body[:-1],reference)["status"]!="mismatch"
            or review(received,body,bytes(32))["status"]!="mismatch"
            or review(received[:-1],body,reference)["status"]!="count_mismatch"
            or review(received[:3]+received[:1],body,reference)["status"]!="inconsistent"):
        raise ValueError("evidence boundary")
    return dict(plain=plain,optional=enriched,sidecarBytes=len(body),referenceBytes=len(reference))
