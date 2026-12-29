# SPDX-License-Identifier: MIT
"""RAJ1. One offline segmented room job per kit, explicit read-only inspection."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import room_ledger as ledger
from room_changes import require
from room_stats import FIELDS, integer

ROOT = HERE.parent / "build" / "room-jobs"
DB = ROOT / "jobs.sqlite"
LEASE = ROOT / "worker.sqlite"
LIMIT = 16


def open_db(path, mode):
    require(path.resolve() == path, "unsafe_root")
    if mode != "rwc":
        require(path.is_file(), "unknown_job")
    db = sqlite3.connect(path.as_uri()+"?mode="+mode, uri=True, timeout=1)
    if mode != "ro":
        db.execute("PRAGMA synchronous=FULL")
    return db


def source(session, pin):
    require(isinstance(pin,str) and re.fullmatch("[0-9a-f]{64}",pin), "pin")
    meta = ledger.inspect(session,pin)
    require(meta["ticks"] == 6 and meta["mode"] == "PAIR", "incomplete_pair")
    raw = ledger.load(ledger.folder(session)/"room.rn1")
    seal = ledger.load(ledger.folder(session)/"sealed")
    require(json.loads(seal)[-1] == ledger.digest(raw) and ledger.digest(seal) == pin, "source_changed")
    rows = list(ledger.rn.history(raw.splitlines(True)))
    require(len(rows)==12, "count")
    return rows


def summary(rows, count):
    result = {}
    for kind, (field, unit) in enumerate(FIELDS.items(),1):
        samples = [r for r in rows[:2*count] if r["kind"]==kind]
        require([r["seq"] for r in samples]==list(range(1,count+1))
                and all(r["unit"]==unit for r in samples), "gap")
        values = [r["value"] for r in samples]
        result[field] = dict(unit=unit,count=count,total=sum(values),minimum=min(values),maximum=max(values))
    return result


def identity(session, pin, goal):
    require(isinstance(session,str) and re.fullmatch("[0-9a-f]{32}",session), "session")
    require(integer(goal,1,2147483647), "goal")
    require(isinstance(pin,str) and re.fullmatch("[0-9a-f]{64}",pin), "pin")
    return session,goal,pin


def record(session, goal, pin, state, done, result=None):
    data = dict(schema="RAJ1",session=session,goal=goal,pin=pin,state=state,done=done,
                total=6,scope="history",retry=False,receipt="unknown")
    if result is not None:
        data["result"] = result
    return data


def persist(db, data):
    blob = ledger.encode(data)
    db.execute("INSERT OR REPLACE INTO jobs VALUES (?,?,?,?)",
               (data["session"],data["goal"],blob,ledger.digest(blob)))


def current(db, key, rows):
    row = db.execute("SELECT payload,digest FROM jobs WHERE session=? AND goal=?",key[:2]).fetchone()
    if row is None:
        return None
    blob, digest = row
    require(ledger.digest(blob)==digest, "damaged")
    data = json.loads(blob)
    require(data["pin"]==key[2], "source_conflict")
    state, done = data["state"],data["done"]
    require(integer(done,0,6) and state in ("progress","cancel_requested","cancelled","computed"),
            "bad_state")
    require(state!="computed" or done==6, "early_result")
    expected = record(*key,state,done,summary(rows,6) if state=="computed" else None)
    require(ledger.encode(expected)==blob, "damaged")
    return data


def inspect(session,pin,goal,*,cancel=False):
    key = identity(session,pin,goal)
    rows = source(session,pin)
    with closing(open_db(DB,"rw" if cancel else "ro")) as db, db:
        if cancel:
            db.execute("BEGIN IMMEDIATE")
        data = current(db,key,rows)
        require(data is not None, "unknown_job")
        if cancel and data["state"]=="progress":
            data["state"]="cancel_requested"
            persist(db,data)
        return dict(data,outcome=data["state"] if data["state"] in ("computed","cancelled") else "unknown")


def run(session,pin,goal,*,pace_ms=0,feedback=None):
    """Start once. Feedback runs after each commit, outside the journal lock."""
    key = identity(session,pin,goal)
    require(integer(pace_ms,0,5000), "pace")
    rows = source(session,pin)
    require(ROOT.resolve()==ROOT,"unsafe_root")
    ROOT.mkdir(exist_ok=True)
    with closing(open_db(LEASE,"rwc")) as lease:
        lease.execute("PRAGMA busy_timeout=0")
        try:
            lease.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as e:
            if "locked" in str(e):
                raise ValueError("busy") from e
            raise
        with closing(open_db(DB,"rwc")) as db:
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE IF NOT EXISTS jobs (session TEXT,goal INTEGER,payload BLOB,"
                           "digest TEXT,PRIMARY KEY(session,goal))")
                require(current(db,key,rows) is None, "duplicate")
                require(db.execute("SELECT count(*) FROM jobs").fetchone()[0]<LIMIT,"full")
                data = record(*key,"progress",0)
                persist(db,data)
            aggregates = {}
            for step in range(1,8):
                if feedback:
                    feedback(dict(data))
                if pace_ms:
                    time.sleep(pace_ms/1000)
                if step<=6:
                    for row, (name, unit) in zip(rows[2*step-2:2*step],FIELDS.items()):
                        require(row["unit"]==unit and row["seq"]==step,"gap")
                        v = row["value"]
                        part = aggregates.setdefault(name,dict(unit=unit,count=0,total=0,minimum=v,maximum=v))
                        part["count"] += 1
                        part["total"] += v
                        part["minimum"] = min(part["minimum"],v)
                        part["maximum"] = max(part["maximum"],v)
                # Refresh the pinned input before publishing the terminal result.
                if step==7:
                    require(source(session,pin)==rows,"source_changed")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    data = current(db,key,rows)
                    require(data is not None and data["done"]==step-1,"progress_conflict")
                    if data["state"]=="cancel_requested":
                        data["state"]="cancelled"
                    else:
                        require(data["state"]=="progress","terminal")
                        if step==7:
                            require(aggregates==summary(rows,6),"result_mismatch")
                            data = record(*key,"computed",6,aggregates)
                        else:
                            data = record(*key,"progress",step)
                    persist(db,data)
                if data["state"]!="progress":
                    return data


def emit(data):
    print(json.dumps(data,separators=(",",":")),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("operation",choices=["start","status","cancel"])
    parser.add_argument("session")
    parser.add_argument("pin")
    parser.add_argument("goal",type=int)
    parser.add_argument("--pace-ms",type=int,default=0)
    args = parser.parse_args()
    try:
        if args.operation=="start":
            result = run(args.session,args.pin,args.goal,pace_ms=args.pace_ms,feedback=emit)
        else:
            require(not args.pace_ms,"pace_only_for_start")
            result = inspect(args.session,args.pin,args.goal,cancel=args.operation=="cancel")
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError, IndexError) as e:
        reason = str(e) if isinstance(e,ValueError) and re.fullmatch("[a-z_]{1,40}",str(e)) else "storage_or_input"
        emit(dict(schema="RAJ1",state="refused" if reason in ("duplicate","busy","full","incomplete_pair",
                  "session","pin","goal","pace","pin_mismatch","pace_only_for_start") else "unknown",
                  reason=reason,retry=False))
        return 2
    emit(result)
    return 0


if __name__=="__main__":
    sys.exit(main())
