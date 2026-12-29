# SPDX-License-Identifier: MIT
"""Explicit room participants, owned by one application. No host discovery."""
import argparse
import asyncio
from dataclasses import dataclass
import json
from pathlib import Path
import re
import secrets
import sys
from time import monotonic_ns

sys.path.insert(0,str(Path(__file__).resolve().parent))
import room_stats
from room_changes import launch, exchange, require, Snapshot
from room_profile import rn

SCHEMA = "RLD1"
LIMIT = 32
VERSIONS = {"room":"RNP1", "archive":"RPJ1", "stats":"RQS1"}
STATE = {"room":("configured","active","paused","exhausted","closed"),
         "archive":("verified",), "stats":("answered",)}


@dataclass(frozen=True)
class Registration:
    owner: str
    generation: int
    role: str
    session: str


@dataclass
class Entry:
    handle: Registration
    until: int
    state: str
    dependency: Registration | None
    pin: str | None
    reason: str = ""
    child: object = None


class Directory:
    """Single-owner, single-event-loop directory. Never polls a process or a file."""
    def __init__(self, ttl_ms=5000, *, clock=monotonic_ns):
        require(room_stats.integer(ttl_ms,1,60000),"ttl")
        self._ttl = ttl_ms*1000000
        self._clock = clock
        self._last = 0
        self._invalid = False
        self._owner = secrets.token_hex(16)
        self._seen = set()
        self._entries = {}

    def _now(self):
        now = self._clock()
        if type(now) is not int or now < self._last:
            self._invalid = True
        if self._invalid:
            raise ValueError("clock_unknown")
        self._last = now
        return now

    def _entry(self, handle):
        require(type(handle) is Registration and handle.owner==self._owner,"foreign_directory")
        entry = self._entries.get(handle.role)
        require(entry is not None and entry.handle==handle,"stale_generation")
        return entry

    @staticmethod
    def _state(e, now):
        if e.reason:
            return e.reason
        if now >= e.until:
            return "expired"
        if e.child is not None and e.child.returncode is not None:
            return "unknown"
        return e.state

    def register(self, role, session, version, state, *, dependency=None, pin=None):
        now = self._now()
        require(role in VERSIONS and version==VERSIONS[role],"interface_version")
        require(type(session) is str and re.fullmatch("[0-9a-f]{32}",session),"session")
        require(state in STATE[role],"lifecycle")
        require((role=="archive" and type(pin) is str and re.fullmatch("[0-9a-f]{64}",pin))
                or (role!="archive" and pin is None),"archive_pin")
        if role=="stats":
            upstream = self._entry(dependency)
            require(dependency.role=="archive" and self._state(upstream,now)=="verified","dependency")
        else:
            require(dependency is None,"dependency")
        require((role,session) not in self._seen,"duplicate_session")
        previous = self._entries.get(role)
        require(previous is None or self._state(previous,now) in
                ("closed","withdrawn","expired","unknown"),"occupied")
        require(len(self._seen)<LIMIT,"directory_full")
        self._seen.add((role,session))
        handle = Registration(self._owner,len(self._seen),role,session)
        self._entries[role] = Entry(handle,now+self._ttl,state,dependency,pin)
        return handle

    def _owned(self, handle, child):
        self._entry(handle).child = child
        return handle

    def withdraw(self, handle, *, confirmed=True):
        now = self._now()
        entry = self._entry(handle)
        require(type(confirmed) is bool and not entry.reason and now<entry.until,"terminal")
        entry.reason = "withdrawn" if confirmed else "unknown"

    def snapshot(self):
        now = self._now()
        nodes, edges = {}, []
        for role,e in self._entries.items():
            state = self._state(e,now)
            h = e.handle
            node = dict(session=h.session,generation=h.generation,version=VERSIONS[role],
                        last_report=e.state,status=state,remaining_ns=max(0,e.until-now) if not e.reason else 0,
                        interfaces=[])
            if role=="room":
                node["interfaces"] = ["RPE1 STATE","RN1 /room/temp temperature/1 mC",
                                      "RN1 /room/humidity humidity/1 m%RH"]
            elif role=="archive":
                node["interfaces"] = ["RN1 history","RPJ1 parameter history"]
                node["pin"] = e.pin
            else:
                node["interfaces"] = ["RQS1 historical range"]
                upstream = self._entries["archive"]
                bound = upstream.handle==e.dependency
                reason = self._state(upstream,now) if bound else "replaced"
                edges.append(dict(reader=role,source="archive",session=e.dependency.session,
                                  generation=e.dependency.generation,status=reason))
                if state=="answered" and reason!="verified":
                    node["status"] = "dependency_unknown"
            node["within_lease"] = node["status"] in ("active","answered","verified")
            nodes[role] = node
        return dict(schema=SCHEMA,owner=self._owner,at_ns=now,nodes=nodes,edges=edges,
                    scope="local_snapshot",retry=False)


def register_archive(directory,session,pin):
    room_stats.archive(session,pin)
    return directory.register("archive",session,"RPJ1","verified",pin=pin)


async def register_stats(directory,reader,archive):
    upstream = directory._entry(archive)
    require(reader.source==(archive.session,upstream.pin),"source_mismatch")
    ticket,reply = await reader.begin(1,"humidity",2,5)
    require(reply["status"]=="pending","query_not_admitted")
    reply = await reader.finish(ticket)
    require(reply["status"]=="result" and reply["source"]==dict(session=archive.session,pin=upstream.pin)
            and reply["stats"]["count"]==4,"query_unknown")
    handle = directory.register("stats",reader.session,reply["api"],"answered",dependency=archive)
    return directory._owned(handle,reader.process)


async def register_pair(directory,proc,sid,pair):
    # No request is sent from snapshot(). Registration uses an actual pair and a state reply.
    require(pair["session"]==sid and pair["schema"]=="RNP1" and pair["status"]=="ok","pair")
    stamps = set()
    for k,name in enumerate(("row","humidity_row"),1):
        row = rn.decode((pair[name]+"\n").encode("ascii"))
        require(row["kind"]==k and row["seq"]==pair["sequence"],"pair_type")
        stamps.add((row["capture"],row["visible"]))
    require(len(stamps)==1,"pair_time")
    state = await exchange(proc,f"RPE1 {sid} STATE")
    snap = Snapshot.parse(state,sid)
    require(state["status"]=="ok" and snap.revision==pair["revision"]
            and state["sequence"]==pair["sequence"] and state["state"]==pair["state"]=="active","state")
    label = "exhausted" if state["sequence"]>=6 else "active"
    return directory._owned(directory.register("room",sid,state["schema"],label),proc)


async def example(session,pin,emit):
    directory = Directory()
    source = register_archive(directory,session,pin)
    async with room_stats.connect(source=(session,pin)) as reader:
        stats = await register_stats(directory,reader,source)
        async with launch() as (proc,sid):
            require((await exchange(proc,f"RNP1 {sid} 0 START"))["status"]=="ok","startup")
            pair = await exchange(proc,f"RNP1 {sid} 1 PAIR")
            live = await register_pair(directory,proc,sid,pair)
            emit(directory.snapshot())
            closed = await exchange(proc,f"RNP1 {sid} 2 CLOSE")
            require(closed["session"]==sid and closed["status"]=="ok" and closed["state"]=="closed","close")
        directory.withdraw(live)
        emit(directory.snapshot())
    directory.withdraw(stats)
    directory.withdraw(source)
    emit(directory.snapshot())


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("session")
    parser.add_argument("pin")
    args = parser.parse_args()
    try:
        asyncio.run(asyncio.wait_for(example(args.session,args.pin,
                    lambda graph: print(json.dumps(graph,separators=(",",":")),flush=True)),30))
    except (ValueError,RuntimeError,KeyError,TypeError,IndexError,EOFError,OSError,asyncio.TimeoutError):
        print(json.dumps(dict(schema=SCHEMA,status="unknown",retry=False)))
        sys.exit(2)
