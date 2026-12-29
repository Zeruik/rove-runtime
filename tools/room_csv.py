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
                subscriber_visible_ns="unknown",processing="unknown",requiresArchiveDigest=True)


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


def convert(data,*,profile,operation,pin):
    require(profile==PROFILE,"unsupported_profile")
    require(type(data) is bytes and len(data)<=LIMIT,"input_limit")
    require(type(pin) is str and re.fullmatch("[0-9a-f]{64}",pin),"expected_digest")
    if operation=="export":
        require(sha256(data).hexdigest()==pin,"archive_mismatch")
        result=table(data,pin)
    elif operation=="restore":
        result=restore(data,pin)
    else:
        raise ValueError("unsupported_operation")
    require(len(result)<=LIMIT,"output_limit")
    return result


if __name__=="__main__":
    if sys.argv[1:]==["describe"]:
        print(json.dumps(capabilities()))
    else:
        try:
            require(len(sys.argv)==4,"usage: describe | room-csv/1 export|restore SHA256")
            result=convert(sys.stdin.buffer.read(LIMIT+1),profile=sys.argv[1],
                           operation=sys.argv[2],pin=sys.argv[3])
        except ValueError as exc:
            print(json.dumps(dict(error=str(exc),retry=False)),file=sys.stderr)
            sys.exit(2)
        sys.stdout.buffer.write(result)
