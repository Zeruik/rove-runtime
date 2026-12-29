# SPDX-License-Identifier: MIT
"""One built-in, bounded RFC 4180 profile for trusted synthetic RN1 history."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys

if __package__:
    from . import rove_node as rn
else:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from tools import rove_node as rn

PROFILE="room-csv/1"
FIELDS="profile archive_sha256 source clock kind unit sequence capture_ns recorded_visible_ns value subscriber_visible_ns processing".split()
UNITS={"temperature":"mC","relative_humidity":"m%RH"}
NAMES=tuple(UNITS)
LIMIT=16384
ROWS=64


def capabilities():
    return dict(profile=PROFILE,media="text/csv",columns=list(FIELDS),units=dict(UNITS),
                schema="RN1-HISTORY",operations=["export","restore"],clock="sim_ns",
                rows=ROWS,bytes=LIMIT,source="lab",scope="history",live=False,
                subscriber_visible_ns="unknown",processing="unknown",requiresArchiveDigest=True,
                preview="room-preview/1",known=list(KNOWN),unknownOnly=list(UNKNOWN),
                unavailable=list(UNAVAILABLE),builtin=True,requiredLimit=16,
                formats={"export":["RN1-HISTORY",PROFILE],"restore":[PROFILE,"RN1-HISTORY"]})


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def table(raw,pin):
    # Exhaust history() before making even the first row available.
    rows=list(rn.history(raw.splitlines(True)))
    require(1<=len(rows)<=ROWS,"row_count")
    out=io.StringIO(newline="")
    writer=csv.writer(out,lineterminator="\r\n")
    writer.writerow(FIELDS)
    for r in rows:
        require(r["kind"] in (1,2),"unsupported_kind")
        name=NAMES[r["kind"]-1]
        require(r["unit"]==UNITS[name],"unit")
        writer.writerow([PROFILE,pin,"lab","sim_ns",name,r["unit"],r["seq"],r["capture"],
                         r["visible"],r["value"],"unknown","unknown"])
    return out.getvalue().encode("ascii")


def restore(data,pin):
    try:
        rows=list(csv.reader(io.StringIO(data.decode("ascii"),newline=""),strict=True))
    except (UnicodeError,csv.Error):
        raise ValueError("csv_syntax") from None
    require(rows and rows[0]==FIELDS,"columns")
    require(1<=len(rows)-1<=ROWS,"row_count")
    body=bytearray()
    for i,row in enumerate(rows[1:],2):
        require(len(row)==len(FIELDS),f"width_{i}")
        profile,digest,source,clock,kind,unit,seq,cap,visible,value,*unknown=row
        for label,actual,expected in (("profile",profile,PROFILE),("origin",digest,pin),
                                      ("source",source,"lab"),("clock",clock,"sim_ns")):
            require(actual==expected,f"{label}_{i}")
        require(kind in UNITS,f"kind_{i}")
        require(unit==UNITS[kind],f"unit_{i}")
        require(unknown==["unknown","unknown"],f"receipt_{i}")
        require(all(re.fullmatch(r"-?[0-9]{1,19}",n) for n in (seq,cap,visible,value)),f"integer_{i}")
        body.extend(f"RN1 lab {NAMES.index(kind)+1} {seq} {cap} {visible} {value}\n".encode())
    raw=rn.MAGIC+body+b"END "+sha256(body).hexdigest().encode()+b"\n"
    require(table(raw,pin)==data,"noncanonical_csv")
    require(sha256(raw).hexdigest()==pin,"archive_mismatch")
    return raw


UNKNOWN=("subscriber_visible_ns","processing")
UNAVAILABLE=("session","publisher","generation","utc_ns","variance","deadline_ns","prediction")
KNOWN=tuple(FIELDS[1:-2])


def select(profile,operation,required=()):
    require(profile==PROFILE,"unsupported_profile")
    require(operation in ("export","restore"),"unsupported_operation")
    require(type(required) in (list,tuple) and len(required)<=16,"requirements")
    for field in required:
        require(type(field) is str and field in KNOWN+UNKNOWN+UNAVAILABLE,"unsupported_field")
        require(field not in UNKNOWN,"unknown_only_"+field)
        require(field not in UNAVAILABLE,"unavailable_"+field)
    return PROFILE


def diagnostics(data):
    """Location hints only. convert() remains the acceptance authority."""
    try:
        rows=list(csv.reader(io.StringIO(data.decode("ascii"),newline=""),strict=True))
    except (UnicodeError,csv.Error):
        return ["csv_syntax"]
    if not rows or rows[0]!=FIELDS:
        header=rows[0] if rows else []
        issues=["missing_"+f for f in FIELDS if f not in header]
        issues.extend("unavailable_"+f for f in UNAVAILABLE if f in header)
        if any(f not in FIELDS+list(UNAVAILABLE) for f in header):
            issues.append("unrecognized_column")
        if len(header)!=len(set(header)):
            issues.append("duplicate_column")
        return issues or ["column_order"]
    if len(rows)>ROWS+1:
        return ["row_count"]
    for i,row in enumerate(rows[1:],2):
        if len(row)!=len(FIELDS):
            return [f"width_{i}"]
        item=dict(zip(FIELDS,row))
        issues=[]
        for key in FIELDS:
            if not item[key]:
                issues.append(f"missing_{key}_{i}")
            elif key in UNKNOWN and item[key]!="unknown":
                issues.append(f"cannot_preserve_{key}_{i}")
            elif key in ("clock","source","unit","kind","profile"):
                expected=dict(clock="sim_ns",source="lab",profile=PROFILE,
                              kind=item["kind"] if item["kind"] in UNITS else None,
                              unit=UNITS.get(item["kind"]))
                if expected[key]!=item[key]:
                    issues.append(f"unsupported_{key}_{i}")
        if issues:
            return issues
    return []


def preview(data,*,profile,operation,pin,required=()):
    report=dict(schema="room-preview/1",selected=None,eligible=False,retry=False)
    try:
        select(profile,operation,required)
        result=convert(data,profile=profile,operation=operation,pin=pin)
    except ValueError as exc:
        hints=[]
        if profile==PROFILE and operation=="restore" and type(data) is bytes and len(data)<=LIMIT:
            hints=diagnostics(data)
        return dict(report,error=str(exc),fields=hints)
    archive=data if operation=="export" else result
    rows=list(rn.history(archive.splitlines(True)))
    first=rows[0]
    return dict(report,selected=PROFILE,eligible=True,operation=operation,
                archive_sha256=pin,inputBytes=len(data),outputBytes=len(result),
                outputSha256=sha256(result).hexdigest(),scope="history",clock="sim_ns",
                unknownOnly=UNKNOWN,unavailable=UNAVAILABLE,
                counts={name:sum(r["kind"]==k for r in rows) for k,name in enumerate(NAMES,1)},
                firstRecorded=dict(source=first["source"],kind=NAMES[first["kind"]-1],
                                   unit=first["unit"],sequence=first["seq"],capture_ns=first["capture"],
                                   recorded_visible_ns=first["visible"],value=first["value"]))


def convert(data,*,profile,operation,pin,required=()):
    select(profile,operation,required)
    require(type(data) is bytes and len(data)<=LIMIT,"input_limit")
    require(type(pin) is str and re.fullmatch("[0-9a-f]{64}",pin),"expected_digest")
    if operation=="export":
        require(sha256(data).hexdigest()==pin,"archive_mismatch")
        result=table(data,pin)
    else:
        result=restore(data,pin)
    require(len(result)<=LIMIT,"output_limit")
    return result


if __name__=="__main__":
    if sys.argv[1:]==["describe"]:
        print(json.dumps(capabilities()))
    elif sys.argv[1:2]==["preview"] and len(sys.argv)>=5:
        report=preview(sys.stdin.buffer.read(LIMIT+1),profile=sys.argv[2],
                       operation=sys.argv[3],pin=sys.argv[4],required=sys.argv[5:])
        print(json.dumps(report))
        sys.exit(0 if report["eligible"] else 2)
    else:
        try:
            require(len(sys.argv)>=4,"usage: describe | room-csv/1 export|restore SHA256")
            result=convert(sys.stdin.buffer.read(LIMIT+1),profile=sys.argv[1],
                           operation=sys.argv[2],pin=sys.argv[3],required=sys.argv[4:])
        except ValueError as exc:
            print(json.dumps(dict(error=str(exc),retry=False)),file=sys.stderr)
            sys.exit(2)
        sys.stdout.buffer.write(result)
