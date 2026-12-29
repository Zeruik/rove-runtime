# SPDX-License-Identifier: MIT
"""RSL1 local room lesson. Overlay on the unchanged Observation SDK Preview 2."""
import argparse
import asyncio
from dataclasses import dataclass
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if (ROOT/"rove_observation").is_dir():
    from rove_observation import Session, history
    from rove_observation.room_delivery import identity, BODY
else:
    from tools.observation_entry import Session, history
    from tools.room_delivery import identity, BODY


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


@dataclass(frozen=True)
class Ticket:
    session: str
    reader: str
    kind: int
    generation: int
    seq: int


class Subscription:
    """Single asyncio loop. One named reader, up to six fixed room deliveries."""
    def __init__(self, session, name, kind, *, receipts=False, capacity=6):
        check(type(kind) is int and kind in (1, 2) and type(receipts) is bool, "profile")
        self._session = session
        self._topic = session.topics["/room/temp" if kind == 1 else "/room/humidity"]
        check((self._topic.kind, self._topic.count) == (kind, 6 if kind == 1 else 3), "wrong_room")
        self._id, self._name, self._kind = identity(session), name, kind
        self._capacity = capacity
        self._ledger = {} if receipts else None
        self._generation = self._cursor = 0
        self._state = "detached"
        self._busy = False
        self.reconnect()

    def _refresh(self):
        if self._state in ("active","detached"):
            try:
                check(identity(self._session) == self._id, "session_changed")
            except ValueError:
                self._seal("unknown")

    @property
    def session_id(self):
        return self._id

    @property
    def state(self):
        self._refresh()
        return self._state

    def reconnect(self):
        self._refresh()
        check(self._state == "detached" and not self._busy and self._generation < 2**32-1, "not_reconnectable")
        r = self._session.subscribe(self._name, self._topic.name, self._topic.schema,
                                    capacity=self._capacity)
        self._reader = r
        self._generation += 1
        self._state = "active"

    def _seal(self, state):
        self._state = state
        if self._ledger is not None:
            for key in self._ledger:
                if self._ledger[key] == "pending":
                    self._ledger[key] = "unknown"

    def detach(self):
        self._refresh()
        check(self._state == "active", "not_active")
        event = self._reader.stop()
        self._seal("detached")
        return event

    def cancel(self):
        self._refresh()
        if self._state == "cancelled":
            return "duplicate"
        check(self._state == "active", "not_active")
        self._reader.stop(revoke=True)
        self._seal("cancelled")
        return "cancelled"

    async def read(self):
        self._refresh()
        check(self._state == "active" and not self._busy, "not_readable")
        self._busy = True
        try:
            event = await self._reader.read()
            check((event["session"], event["reader"], event["kind"], event["generation"]) ==
                  (self._id, self._name, self._kind, self._generation), "wrong_owner")
            tag = event["event"]
            if tag == "end":
                check(self._cursor == event["through"], "missing_tail")
                self._seal("closed")
            elif tag == "gap":
                check(event["first"] == self._cursor+1, "bad_gap")
                self._cursor = event["last"]
            else:
                check(tag in ("observation","expired") and event["seq"] == self._cursor+1,
                      "discontinuity")
                self._cursor += 1
                if tag == "observation" and self._ledger is not None:
                    key = Ticket(self._id, self._name, self._kind, self._generation, self._cursor)
                    self._ledger[key] = "pending"
                    event["ticket"] = key
            return event
        except (asyncio.CancelledError, ValueError):
            if self._state == "active":
                self._seal("unknown")
                self._reader.stop(revoke=True)
            raise
        finally:
            self._busy = False

    def confirm(self, key):
        self._refresh()
        if self._ledger is None:
            return "disabled"
        if (type(key) is not Ticket or type(key.session) is not str or type(key.reader) is not str
                or any(type(x) is not int for x in (key.kind,key.generation,key.seq))
                or (key.session,key.reader,key.kind) != (self._id,self._name,self._kind)):
            return "wrong_owner"
        if key.generation != self._generation:
            return "stale"
        if self._state != "active":
            return "inactive"
        if self._ledger.get(key) == "confirmed":
            return "duplicate"
        if self._ledger.get(key) != "pending":
            return "not_delivered"
        self._ledger[key] = "confirmed"
        return "confirmed"

    def results(self):
        self._refresh()
        return None if self._ledger is None else self._ledger.copy()


async def lesson(receipts=False, exercise=False, *, metrics=None):
    exe = ROOT/("room.exe" if sys.platform == "win32" else "room")
    check(exe.resolve() == exe and exe.is_file(), "compile_room_first")
    base = ROOT/"build"/"room-lifecycle"
    check(base.resolve() == base, "bad_root")
    base.mkdir(parents=True, exist_ok=True)
    trace = []
    values = {}
    async with Session(exe) as owner:
        sid = identity(owner)
        path = base/(sid+".rn1")
        readers = [Subscription(owner, name, k, receipts=receipts)
                   for k,name in [(1,"temperature"),(2,"humidity")]]

        async def drain(sub, k):
            values[k] = []
            while True:
                e = await sub.read()
                tag, gen = e["event"], e["generation"]
                if tag == "end":
                    trace.append((k, gen, "close", e["through"]))
                    return
                if tag == "gap":
                    for n in range(e["first"], e["last"]+1):
                        trace.append((k, gen, "gap", n))
                    continue
                seq = e["seq"]
                trace.append((k, gen, tag, seq))
                if tag == "expired":
                    continue
                values[k].append(e["row"]["value"])
                key = e.get("ticket")
                if exercise and k == 1 and seq == 2:
                    sub.detach()
                    trace.append((k, gen, "detach", seq))
                    sub.reconnect()
                    trace.append((k, gen+1, "reconnect", seq))
                    if receipts:
                        trace.append((k, gen, sub.confirm(key), seq))
                elif exercise and k == 2 and seq == 2:
                    sub.cancel()
                    trace.append((k, gen, "cancel", seq))
                    if receipts:
                        trace.append((k, gen, sub.confirm(key), seq))
                    return
                elif receipts:
                    trace.append((k, gen, sub.confirm(key), seq))
                    if seq == 1:
                        trace.append((k, gen, sub.confirm(key), seq))

        owner.start(path)
        await asyncio.gather(drain(readers[0], 1), drain(readers[1], 2))
        receipt = await owner.finish()
        check(receipt["sha256"] == BODY and receipt["counts"] == {1:6,2:3}, "incomplete")
    if metrics is not None:
        metrics.update(rx=receipt["rx_B"], tx=receipt["tx_B"])
    rows = history(path, expected_sha256=BODY)
    check(len(rows)==9 and all(r["event"]=="history" for r in rows), "history")
    return dict(schema="RSL1", session=sid, receiptMode=receipts, retry=False,
                readerStates=[s.state for s in readers], values=values, trace=trace,
                receipts=[None if not receipts else [[t.generation,t.seq,v]
                          for t,v in s.results().items()] for s in readers],
                archiveBytes=path.stat().st_size, historyRows=len(rows), body=BODY)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--receipts", action="store_true")
    parser.add_argument("--exercise", action="store_true")
    parser.add_argument("--trace", action="store_true", help="C++ verifier stream")
    args = parser.parse_args()
    try:
        result = asyncio.run(lesson(args.receipts, args.exercise))
    except (ValueError,OSError,TimeoutError):
        sys.exit("RSL1 incomplete. Check the fixed publisher and archive. No automatic retry.")
    if args.trace:
        print("RSL1", result["session"], int(args.receipts))
        for row in result["trace"]:
            print(result["session"], *row)
        print("END", result["body"])
    else:
        print(json.dumps(result, separators=(",",":")))
