# SPDX-License-Identifier: MIT
"""RQS1 local read-only queries on one completed synthetic room/1 snapshot."""
import argparse
import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
from time import monotonic_ns

HERE = Path(__file__).resolve()
API = "RQS1"
FIELDS = {"temperature": "mC", "humidity": "m%RH"}
LIMIT = 32
PENDING = 2


def integer(n, low, high):
    return type(n) is int and low <= n <= high


def valid(q):
    return (len(q) == 4 and type(q[0]) is str and q[0] in FIELDS
            and integer(q[1], 1, 6) and integer(q[2], q[1], 6) and integer(q[3], 1, 60000))


class Table:
    def __init__(self, snapshot):
        self.session = snapshot["session"]
        self.rows = snapshot["samples"]
        if snapshot["status"] != "complete" or len(self.rows) != 12:
            raise ValueError("incomplete snapshot")
        self.jobs = {}

    def dispatch(self, request):
        if type(request) is not list or len(request) < 4:
            return [API, self.session, 0, "invalid"]
        schema, sid, key, op, *query = request
        if not integer(key, 1, 2147483647):
            return [API, self.session, 0, "invalid"]
        reply = [API, self.session, key]
        if schema != API:
            return reply + ["version"]
        if sid != self.session:
            return reply + ["stale_session"]
        if op not in ("begin", "cancel", "finish") or (query and op != "begin"):
            return reply + ["invalid"]
        now = monotonic_ns()
        for item in self.jobs.values():
            if item[2] == "pending" and now >= item[1]:
                item[2] = "expired"
        job = self.jobs.get(key)
        if op == "begin":
            if not valid(query):
                return reply + ["invalid"]
            if job:
                return reply + ["duplicate" if query == job[0] else "conflict", job[2]]
            if len(self.jobs) == LIMIT:
                return reply + ["limit"]
            if sum(j[2] == "pending" for j in self.jobs.values()) >= PENDING:
                self.jobs[key] = [query, now, "busy"]
                return reply + ["busy"]
            self.jobs[key] = [query, now + query[3]*1000000, "pending"]
            return reply + ["pending"]
        if not job:
            return reply + ["unknown"]
        if job[2] != "pending":
            return reply + ["terminal", job[2]]
        if op == "cancel":
            job[2] = "cancelled"
            return reply + ["cancelled"]
        field, lo, hi, _ = job[0]
        rows = [r for r in self.rows if r["unit"] == FIELDS[field] and lo <= r["seq"] <= hi]
        if [r["seq"] for r in rows] != list(range(lo, hi+1)):
            job[2] = "gap"
            return reply + ["gap"]
        values = [r["value"] for r in rows]
        result = dict(field=field, unit=FIELDS[field], first=lo, last=hi, count=len(rows),
                      minimum=min(values), maximum=max(values), total=sum(values),
                      late=sum(r["event"] == "late" for r in rows), scope="history")
        if monotonic_ns() >= job[1]:
            job[2] = "expired"
            return reply + ["expired"]
        job[2] = "computed"
        return reply + ["result", result]


def serve():
    sys.path.insert(0, str(HERE.parent))
    from room_cli import observe
    table = Table(asyncio.run(observe()))
    print(json.dumps([API, table.session, 0, "ready"]), flush=True)
    for _ in range(128):
        line = sys.stdin.buffer.readline(513)
        if not line or len(line) > 512 or not line.endswith(b"\n"):
            return
        try:
            request = json.loads(line.decode("ascii"))
        except ValueError:
            request = None
        print(json.dumps(table.dispatch(request), separators=(",", ":")), flush=True)


@dataclass(frozen=True)
class Ticket:
    session: str
    key: int


class Client:
    def __init__(self, process, sid):
        self.process, self.session = process, sid
        self.closed = self.waiting = False
        self.pending = {}

    async def _call(self, ticket, op, query=(), timeout=5):
        if self.closed:
            raise RuntimeError("session closed")
        if self.waiting:
            raise RuntimeError("one exchange at a time")
        if (type(ticket) is not Ticket or not integer(ticket.key, 1, 2147483647)
                or not isinstance(ticket.session, str) or not re.fullmatch("[0-9a-f]{32}", ticket.session)
                or type(timeout) not in (int, float) or not 0 < timeout <= 60):
            raise ValueError("ticket or timeout")
        p = self.process
        key = ticket.key
        request = [API, ticket.session, key, op, *query]

        async def exchange():
            p.stdin.write(json.dumps(request).encode("ascii")+b"\n")
            await p.stdin.drain()
            line = await p.stdout.readline()
            if not line.endswith(b"\n"):
                raise EOFError
            return json.loads(line)

        self.waiting = True
        try:
            r = await asyncio.wait_for(exchange(), timeout)
            if (type(r) is not list or len(r) not in (4, 5) or r[:3] != [API, self.session, key]
                    or type(r[2]) is not int or type(r[3]) is not str):
                raise ValueError("reply")
            status = r[3]
            allowed = {"begin": {"pending","duplicate","conflict","busy","limit","invalid"},
                       "finish": {"result","terminal","unknown","expired","gap"},
                       "cancel": {"cancelled","terminal","unknown"}}
            if ticket.session != self.session:
                if r[3:] != ["stale_session"]:
                    raise ValueError("session")
            elif status not in allowed[op]:
                raise ValueError("status")
            if (len(r)==5) != (status in ("result","terminal","duplicate","conflict")):
                raise ValueError("payload")
            out = dict(api=API, session=ticket.session, id=key, status=status, retry=False)
            if status == "result":
                data = r[4]
                if (type(data) is not dict or data.get("scope") != "history"
                        or data.get("field") not in FIELDS or data.get("unit") != FIELDS[data["field"]]
                        or not integer(data.get("first"),1,6) or not integer(data.get("last"),data["first"],6)
                        or not integer(data.get("count"),1,6) or data["count"] != data["last"]-data["first"]+1
                        or not integer(data.get("late"),0,data["count"])
                        or not all(type(data.get(k)) is int for k in ("minimum","maximum","total"))
                        or not data["minimum"]*data["count"] <= data["total"] <= data["maximum"]*data["count"]):
                    raise ValueError("stats")
                if self.pending.get(key) != (data["field"],data["first"],data["last"]):
                    raise ValueError("request mismatch")
                out["stats"] = data
            elif len(r)==5:
                if r[4] not in ("pending","busy","computed","expired","cancelled","gap"):
                    raise ValueError("state")
                out["state"] = r[4]
            if status == "pending":
                if key in self.pending or len(self.pending) >= LIMIT:
                    raise ValueError("duplicate acceptance")
                self.pending[key] = tuple(query[:3])
            if status in ("cancelled","terminal","result","expired","gap"):
                self.pending.pop(key,None)
            return out
        except asyncio.CancelledError:
            self.closed = True
            raise
        except (EOFError, OSError, ValueError, TypeError, asyncio.TimeoutError) as e:
            self.closed = True
            return dict(api=API, session=ticket.session, id=key, status="unknown",
                        reason="timeout" if isinstance(e, asyncio.TimeoutError) else "transport_or_reply", retry=False)
        finally:
            self.waiting = False

    async def begin(self, key, field, first=1, last=6, ttl_ms=5000):
        query = [field, first, last, ttl_ms]
        if not valid(query):
            raise ValueError("query")
        ticket = Ticket(self.session, key)
        return ticket, await self._call(ticket, "begin", query)

    async def finish(self, ticket, timeout=5):
        return await self._call(ticket, "finish", timeout=timeout)

    async def cancel(self, ticket):
        return await self._call(ticket, "cancel")


@asynccontextmanager
async def connect():
    p = await asyncio.create_subprocess_exec(sys.executable,"-I","-B","-S",str(HERE),"--serve",
                                            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,limit=1024)
    client = None
    try:
        hello = json.loads(await asyncio.wait_for(p.stdout.readline(), 15))
        if (type(hello) is not list or len(hello)!=4 or hello[0]!=API or hello[2:]!=[0,"ready"]
                or not re.fullmatch("[0-9a-f]{32}",hello[1])):
            raise ValueError("handshake")
        client = Client(p, hello[1])
        yield client
    finally:
        if client:
            client.closed = True
        p.stdin.close()
        try:
            await asyncio.wait_for(p.wait(),5)
        except asyncio.TimeoutError:
            p.kill()
            await p.wait()
            raise


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("field",choices=FIELDS)
    parser.add_argument("--first",type=int,choices=range(1,7),default=1)
    parser.add_argument("--last",type=int,choices=range(1,7),default=6)
    args = parser.parse_args()
    if args.first > args.last:
        parser.error("first exceeds last")
    async with connect() as c:
        ticket, response = await c.begin(1,args.field,args.first,args.last)
        if response["status"] == "pending":
            response = await c.finish(ticket)
        print(json.dumps(response))
        return 0 if response["status"]=="result" else 2


if __name__=="__main__":
    if sys.argv[1:]==["--serve"]:
        serve()
    else:
        sys.exit(asyncio.run(main()))
