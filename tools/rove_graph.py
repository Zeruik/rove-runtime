# SPDX-License-Identifier: MIT
"""RGD1 asynchronous local discovery. One recorder grant per child."""
import argparse
import asyncio
from dataclasses import asdict, dataclass, replace
from pathlib import Path
import re
import sys
from types import MappingProxyType
import zlib

if __package__:
    from . import rove_node as rn
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rove_node as rn

SCHEMAS = {1:"temperature/1", 2:"humidity/1", 3:"batch/1"}
TRANSITIONS = {"configured":{"active"}, "active":{"paused","closed"},
               "paused":{"active","closed"}, "closed":set()}


@dataclass(frozen=True)
class Topic:
    name: str
    kind: int
    schema: str
    unit: str
    count: int


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def number(token):
    require(re.fullmatch("0|[1-9][0-9]{0,18}",token) and int(token)<2**63,"number")
    return int(token)


def descriptor(line):
    op, name, k, schema, unit, count = line.split(" ")
    kind = number(k)
    require(op=="TOPIC" and len(name)<=96 and
            re.fullmatch(r"(/[A-Za-z_][A-Za-z_0-9]*)+",name), "topic")
    require(kind in SCHEMAS and SCHEMAS[kind]==schema and rn.FIELDS[kind][0]==unit,
            "unsupported_schema_or_unit")
    require(1<=number(count)<=100000,"count")
    return Topic(name,kind,schema,unit,int(count))


class Graph:
    """Single event-loop owner. Subscription filters are local to the recorder."""
    def __init__(self, producer, *, pause=False):
        self.exe = Path(producer).resolve(strict=True)
        self.args = ["--pause"] if pause else []
        self.child = self.node = self.archive = None
        self.state = "new"
        self.revision = self.rx = self.tx = self.crc = 0
        self.used = self.cancelled = self.remote_closed = self.complete = False
        self.active_since = 0
        self._reading = asyncio.Lock()
        self._closing = self._launch = None
        self._fanout = None

    async def _read(self):
        async with self._reading:
            require(not self.cancelled,"session_cancelled")
            line = await asyncio.wait_for(self.child.stdout.readline(),10)
            require(not self.cancelled,"session_cancelled")
        self.rx += len(line)
        require(0<len(line)<=256 and line.endswith(b"\n"),"missing_or_truncated")
        return line

    def _update(self, line):
        self.crc = zlib.crc32(line,self.crc)
        return line[:-1].decode("ascii")

    async def __aenter__(self):
        require(self.state=="new","single_session")
        self.state = "starting"
        self._launch = asyncio.create_task(asyncio.create_subprocess_exec(
            str(self.exe),*self.args,stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,limit=512))
        try:
            self.child = await asyncio.shield(self._launch)
            proto,source,state,clock,n = self._update(await self._read()).split(" ")
            require((proto,source,state,clock)==("RGD1","/lab/source","configured","sim_ns")
                    and 1<=number(n)<=3,"unsupported_graph")
            topics, kinds = {}, {}
            for _ in range(int(n)):
                t = descriptor(self._update(await self._read()))
                require(t.name not in topics and t.kind not in kinds,"duplicate_topic_or_kind")
                topics[t.name] = t
                kinds[t.kind] = t
            self.topics = MappingProxyType(topics)
            self.kinds = MappingProxyType(kinds)
            self.state = state
            return self
        except BaseException:
            await self.close()
            raise

    async def _grant(self, request):
        require(self.state=="configured" and not self.used,"already_granted")
        self.used = True
        self.child.stdin.write(request)
        self.tx += len(request)
        await self.child.stdin.drain()
        self.child.stdin.close()

    async def _finish(self):
        async with self._reading:
            require(not self.cancelled,"session_cancelled")
            require(not await asyncio.wait_for(self.child.stdout.read(1),10),"trailing_data")
        require(await asyncio.wait_for(self.child.wait(),10)==0,"child_exit")
        require(not self.cancelled,"session_cancelled")

    async def list_only(self):
        require(self._fanout is None,"recorder_reserved")
        await self._grant(b"LIST\n")
        await self._finish()
        self.state = "closed"
        return tuple(self.topics.values())

    def revoke(self,name):
        require(not self._fanout,"use_reader_stop")
        require(self.node is not None and name in self.topics,"no_subscription")
        return self.node.revoke(self.topics[name].kind)

    def _transition(self, raw):
        _,revision,state,stamp = raw.split(" ")
        require(state in TRANSITIONS[self.state] and number(revision)==self.revision+1,
                "lifecycle_order")
        now = number(stamp)
        events = self.node.advance(now)
        if state!="active":
            events.extend(self.node.event("invalid",reason=state,**p)
                          for p in self.node.pending.values())
            self.node.pending.clear()
            self.node.sent.clear()
        if state=="active":
            self.active_since = now
        self.state, self.revision = state, int(revision)
        self.remote_closed = state=="closed"
        events.append(dict(schema="RGD1",event="state",source="/lab/source",
                           state=state,revision=self.revision,at=now))
        return events

    async def subscribe(self, requests, archive, *, _owner=None):
        """requests maps topic name to (expected schema, Intent). Await final receipt."""
        require(self.state=="configured" and not self.used,"already_granted")
        require(self._fanout is _owner,"recorder_reserved")
        intents = {}
        for name,(schema,intent) in requests.items():
            t = self.topics.get(name)
            require(t is not None and t.schema==schema,"subscription_mismatch")
            intents[t.kind] = intent
        require(intents,"empty_subscription")
        self.node = rn.Node(intents)
        counts = {k:0 for k in self.kinds}
        try:
            with Path(archive).open("xb") as fp:
                self.archive = fp
                writer = rn.Recorder(fp)
                await self._grant(b"RECORD RN1\n")
                while True:
                    require(not self.node.closed,"session_cancelled")
                    line = await self._read()
                    if line.startswith(b"END "):
                        require(self.remote_closed and not self.cancelled and line==f"END {self.crc}\n".encode()
                                and all(counts[k]==t.count for k,t in self.kinds.items()),
                                "incomplete_session")
                        await self._finish()
                        writer.finish()
                        break
                    raw = self._update(line)
                    if raw.startswith("STATE "):
                        events = self._transition(raw)
                    else:
                        require(self.state=="active","inactive_data")
                        row = rn.decode(line)
                        require(row["capture"]>=self.active_since,"before_active_epoch")
                        k = row["kind"]
                        require(k in counts and counts[k]<self.kinds[k].count,"unadvertised_data")
                        events = self.node.feed(line)
                        writer.append(line)
                        counts[k] += 1
                    for e in events:
                        require(not self.node.closed,"session_cancelled")
                        if "kind" not in e or e["kind"] in self.node.intents:
                            yield e
            require(not self.cancelled,"session_cancelled")
            self.complete = True
            yield dict(schema="RGD1",event="receipt",state="complete",counts=counts,
                       sha256=writer.digest.hexdigest(),rx_B=self.rx,tx_B=self.tx)
        finally:
            await self.close()

    async def _reap(self):
        if self._launch is not None:
            try:
                self.child = await self._launch
            except Exception:
                # The entering task reports the launch failure. No child to reap.
                return
        child = self.child
        if child is None:
            return
        child.stdin.close()
        # Allow an already exiting child to be reaped by the asyncio watcher.
        if child.returncode is None:
            try:
                await asyncio.wait_for(child.wait(),0.05)
            except asyncio.TimeoutError:
                if child.returncode is None:
                    try:
                        child.kill()
                    except ProcessLookupError:
                        pass
        # A paused transport may need draining before wait() can finish.
        async with self._reading:
            while await child.stdout.read(4096):
                pass
        await child.wait()

    async def close(self):
        if self._closing is None:
            self.cancelled = not self.complete and not (self.state=="closed" and self.node is None)
            self.state = "closed"
            if self.node is not None:
                self.node.close()
            self._closing = asyncio.create_task(self._reap())
            if self.archive is not None:
                self.archive.close()
        await asyncio.shield(self._closing)

    async def __aexit__(self,*_):
        await self.close()


async def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("producer")
    p.add_argument("--record",type=Path)
    p.add_argument("--topic",action="append",nargs=2,metavar=("NAME","SCHEMA"))
    p.add_argument("--pause",action="store_true")
    p.add_argument("--assist",action="store_true")
    p.add_argument("--notify",action="store_true")
    a = p.parse_args()
    if not a.record and (a.topic or a.assist or a.pause or a.notify):
        p.error("subscription requires --record")
    async with Graph(a.producer,pause=a.pause) as graph:
        if not a.record:
            for t in await graph.list_only():
                sys.stdout.buffer.write(rn.encode(asdict(t)))
            return
        defaults = rn.lab(a.assist).intents
        if not a.notify:
            defaults = {k:replace(i, delta=0) for k,i in defaults.items()}
        pairs = a.topic or [(t.name,t.schema) for t in graph.topics.values()]
        require(len(dict(pairs))==len(pairs),"duplicate_request")
        requests = {name:(schema,defaults[graph.topics[name].kind]) for name,schema in pairs}
        async for event in graph.subscribe(requests,a.record):
            sys.stdout.buffer.write(rn.encode(event))
            sys.stdout.buffer.flush()


if __name__=="__main__":
    try:
        asyncio.run(main())
    except (ValueError,KeyError,TimeoutError,asyncio.TimeoutError,OSError) as exc:
        sys.exit("RGD1 rejected: "+(str(exc) if isinstance(exc,ValueError) else type(exc).__name__))
