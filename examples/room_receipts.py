# SPDX-License-Identifier: MIT
"""One synthetic source, ordinary RFM1 readers and separate processing receipts."""
import asyncio
from io import BytesIO
import json
from pathlib import Path
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.observation_receipts import report

BODY = "5c1b1d10530eba14e2b1d10729cdd8e458f42379bf6a2080b3a2fc847fcda7aa"


class Room:
    """In-memory test source. No subprocess, input file, device or transport."""
    state, used, _fanout, revision, cancelled = "configured", False, None, 1, False

    def __init__(self, graph):
        self.rn = graph.rn
        self.topics = {t.name:t for t in (
            graph.Topic("/room/temp",1,"temperature/1","mC",6),
            graph.Topic("/room/humidity",2,"humidity/1","m%RH",3))}

    async def subscribe(self, requests, archive, *, _owner):
        node = self.rn.Node({t.kind:requests[t.name][1] for t in self.topics.values()})
        writer = self.rn.Recorder(archive)
        yield dict(event="state", state="active", at=0)
        for i in range(6):
            t = i*10000000
            v = t + (8000000 if i == 3 else 1000000)
            for k in ([1,2] if i%2 == 0 else [1]):
                value = 21000+i*100 if k == 1 else 45000+i*50
                line = f"RN1 lab {k} {i//k+1} {t} {v} {value}\n".encode()
                writer.append(line)
                for event in node.feed(line):
                    yield event
        writer.finish()
        yield dict(event="state", state="closed", at=node.now)
        yield dict(event="receipt", counts={1:6,2:3}, sha256=writer.digest.hexdigest())


async def lesson(graph, fanout, enabled=True):
    source = Room(graph)
    hub = fanout.Fanout(source)
    archive = BytesIO()
    kinds = dict(ordinary=1, lagging=1, humidity=2)
    readers = {key:hub.join(key, t.name, t.schema, 2 if key == "lagging" else 6)
               for key, kind in kinds.items() for t in source.topics.values() if t.kind == kind}
    logs = {key:[] for key in readers}
    values = {key:[] for key in readers}
    origin = perf_counter_ns()

    def record(key, e):
        if enabled:
            logs[key].append([perf_counter_ns()-origin,e])

    def tagged(key, op, seq, **extra):
        return dict(schema="RDR1", session=hub.session, reader=key, generation=1,
                    kind=kinds[key], event=op, seq=seq, **extra)

    async def consume(key):
        reader = readers[key]
        while True:
            e = await reader.read()
            record(key,e)
            if e["event"] == "end":
                return
            if e["event"] != "observation":
                continue
            n = e["seq"]
            values[key].append(e["row"]["value"])
            # Lose one acknowledgement after local work. Never retry it.
            if enabled and not (key == "ordinary" and n == 2):
                record(key,tagged(key,"processed",n))
            if key == "humidity" and n == 2:
                record(key,reader.stop(revoke=True))
                return

    _, _, receipt = await asyncio.gather(consume("ordinary"), consume("humidity"), hub.start(archive))
    await consume("lagging")
    raw = archive.getvalue()
    if receipt["sha256"] != BODY:
        raise ValueError("unexpected fixture")
    if enabled:
        # A separate recorder query for just one missed row. No callback invocation.
        rows = list(source.rn.history(raw.splitlines(keepends=True)))
        row = next(r for r in rows if r["kind"] == 1 and r["seq"] == 2)
        record("lagging",tagged("lagging","history",2,row=row))
    results = {key:report(raw,BODY,hub.session,key,k,logs[key]) for key,k in kinds.items()}
    return raw, logs, results, values


if __name__ == "__main__":
    from tools import rove_graph, rove_fanout
    print(json.dumps(asyncio.run(lesson(rove_graph,rove_fanout))[2],indent=2))
