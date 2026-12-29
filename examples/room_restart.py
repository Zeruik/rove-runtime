# SPDX-License-Identifier: MIT
"""RSR1. Post-close, read-only continuation for a trusted synthetic room."""
import argparse
import asyncio
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"examples"))
from room_lifecycle import BODY, check, history, lesson

BASE = ROOT/"build"/"room-lifecycle"
PIN = "820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
# RSL1 exercise contract per slot. The relative order between slots is unconstrained.
TEMP = ("1 observation 1", "1 confirmed 1", "1 duplicate 1", "1 observation 2",
        "1 detach 2", "2 reconnect 2", "1 stale 2", "2 observation 3", "2 confirmed 3",
        "2 expired 4", "2 observation 5", "2 confirmed 5", "2 observation 6",
        "2 confirmed 6", "2 close 6")
HUM = ("1 observation 1", "1 confirmed 1", "1 duplicate 1", "1 observation 2",
       "1 cancel 2", "1 inactive 2")


def file_for(sid, extension):
    check(type(sid) is str and re.fullmatch("[a-f0-9]{32}", sid), "session")
    check(extension in (".rn1", ".rsl", ".pending"), "type")
    path = BASE/(sid+extension)
    check(path.resolve() == path and not path.is_symlink(), "unsafe_path")
    return path


def parse_trace(data, sid):
    lines = data.decode("ascii").split("\n")
    check(lines[0] == f"RSL1 {sid} 1" and lines[-2:] == ["END "+BODY,""], "scope")
    slots = {1:[], 2:[]}
    for line in lines[1:-2]:
        owner, k, tail = line.split(" ", 2)
        check(owner == sid and k in ("1","2"), "owner")
        slots[int(k)].append(tail)
    check(tuple(slots[1]) == TEMP and tuple(slots[2]) == HUM, "lifecycle")
    return {f"{k}/{n}": [int(g), "confirmed" if tag=="confirmed" else "unknown"]
            for k, slot in slots.items() for g, tag, n in (s.split() for s in slot)
            if tag in ("confirmed","stale","inactive")}


def checked_history(sid):
    path = file_for(sid, ".rn1")
    check(path.is_file() and path.stat().st_size == 389, "archive")
    rows = history(path, expected_sha256=BODY)
    check(len(rows)==9 and sha256(path.read_bytes()).hexdigest()==PIN, "archive")
    return rows


async def record(evidence=False):
    check(type(evidence) is bool, "mode")
    pipe = {}
    result = await lesson(evidence, True, metrics=pipe)
    sid = result["session"]
    checked_history(sid)
    size, digest = 0, "-"
    if evidence:
        data = (f"RSL1 {sid} 1\n"+"".join(
            f"{sid} {k} {g} {tag} {n}\n" for k,g,tag,n in result["trace"])+"END "+BODY+"\n").encode()
        tickets = parse_trace(data, sid)
        check(tickets == {f"{k}/{seq}":[g, state] for k, entries in enumerate(result["receipts"],1)
                          for g, seq, state in entries}, "ledger")
        tmp, final = file_for(sid,".pending"), file_for(sid,".rsl")
        check(not final.exists(), "collision")
        with tmp.open("xb") as f:
            check(f.write(data)==len(data),"short_write")
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(final)
        size, digest = len(data), sha256(data).hexdigest()
    return dict(schema="RSR1", session=sid, cursor=f"RSR1:{sid}:{digest}:0",
                stored=389+size, written=389+size, read=3*389, producerPipe=pipe,
                liveCounts=[len(result["values"][i]) for i in (1,2)],
                evidence="sealed" if evidence else "off", retry=False)


def inspect(cursor, *, trace=False):
    check(type(cursor) is str and len(cursor)<=110 and type(trace) is bool, "cursor")
    match = re.fullmatch(r"RSR1:([0-9a-f]{32}):(-|[0-9a-f]{64}):([036])", cursor)
    check(match, "cursor")
    sid, expected, page = match.groups()
    start = int(page)
    rows = checked_history(sid)
    state, size, tickets = "off", 0, {}
    if expected != "-":
        state = "missing"
        try:
            path = file_for(sid,".rsl")
            if path.exists():
                state = "rejected"
                check(path.is_file(), "not_regular")
                with path.open("rb") as f:
                    data = f.read(4097)
                size = len(data)
                check(size <= 4096 and sha256(data).hexdigest()==expected, "mismatch")
                tickets = parse_trace(data,sid)
                state = "matched"
        except (OSError, ValueError):
            state = "rejected"
    if trace:
        check(state=="matched", "no_verified_trace")
        return data
    records = []
    for row in rows[start:start+3]:
        key = f'{row["kind"]}/{row["seq"]}'
        gen, outcome = tickets.get(key,[None,"unknown"])
        records.append(dict(row, receiptGeneration=gen, priorProcessing=outcome))
    return dict(schema="RSR1", session=sid, evidence=state, read=2*389+size,
                records=records, retry=False, historical=True,
                next=cursor[:-1]+str(start+3) if start<6 else None)


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument("operation",choices=("record","read","trace"))
    p.add_argument("cursor", nargs="?")
    p.add_argument("--evidence",action="store_true")
    a = p.parse_args()
    if (a.operation=="record") != (a.cursor is None) or (a.evidence and a.operation!="record"):
        p.error("record [--evidence] | read CURSOR | trace CURSOR")
    try:
        if a.operation=="trace":
            sys.stdout.buffer.write(inspect(a.cursor,trace=True))
            return
        out = asyncio.run(record(a.evidence)) if a.operation=="record" else inspect(a.cursor)
        sys.stdout.buffer.write((json.dumps(out,sort_keys=True,separators=(",",":"))+"\n").encode())
    except (ValueError,OSError,TimeoutError):
        print("RSR1 unavailable: check cursor, fixed producer and files. Processing unknown. No retry.",file=sys.stderr)
        sys.exit(2)


if __name__=="__main__":
    main()
