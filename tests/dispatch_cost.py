# SPDX-License-Identifier: MIT
"""RFC 011 local diagnostic. All times in ns, all traces synthetic."""
import asyncio
from collections import Counter
from contextlib import AsyncExitStack
import json
from pathlib import Path
import sys
import tempfile
import threading
import time
from time import perf_counter_ns as clock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from rove_graph import Graph, rn
from rove_local import Fanout, Callbacks
from rove_recovery import Recoverable

TOPICS = {"slow": ("/lab/temp", "temperature/1", 2),
          "fast": ("/lab/temp", "temperature/1", 1),
          "rh": ("/lab/humidity", "humidity/1", 1)}
MODES = ["plain", "inline", "cold", "warm", "bounded"]


class Paced(Graph):
    async def _grant(self, request):
        await super()._grant(request)
        self.origin = clock()

    async def _read(self):
        line = await super()._read()
        if line.startswith((b"STATE ", b"RN1 ")):
            target = self.origin + int(line.split()[3 if line.startswith(b"STATE ") else 5])
            while (left := target - clock()) > 0:
                await asyncio.sleep(left / 1e9)
        return line


def probe(reader, times):
    take = reader._take

    async def traced():
        e, offered, rev = await take()
        if offered is not None:
            times[e["seq"]] = [offered, clock()]
        return e, offered, rev

    reader._take = traced


async def trial(exe, root, mode, paced, rep):
    path = root / f"{mode}-{paced}-{rep}"
    begin = clock()
    cpu = time.process_time_ns()
    async with (Paced if paced else Graph)(exe, pause=True) as graph, AsyncExitStack() as stack:
        discovered = clock()
        hub = Fanout(graph)
        workers, results, tasks = {}, {}, []
        times = {k: {} for k in TOPICS}

        def make_body(key):
            def body(e, token):
                stamps = times[key][e["seq"]]
                stamps.append(clock())
                if key == "slow" and mode != "plain" and e["seq"] == 1:
                    time.sleep(.100)
                stamps.append(clock())
            return body

        async def consume(key, reader, body):
            counted = Counter()
            gaps, eligible, unknown = [], [], []
            cursor = 0
            while True:
                if key in workers:
                    e = await anext(workers[key])
                else:
                    e, offered, _ = await reader._take()
                    if e["event"] == "observation":
                        body(e, None)
                        e["result"] = "ok" if clock()-offered < 20_000_000 else "timeout"
                returned = clock()
                if e["event"] == "end":
                    assert cursor == e["through"] == (30 if key == "rh" else 60)
                    break
                if e["event"] == "gap":
                    assert e["first"] == cursor+1
                    assert sum(e["causes"].values()) == e["last"]-cursor
                    gaps.append([e["first"], e["last"], e["causes"]])
                    counted.update(e["causes"])
                    eligible.extend(range(cursor+1, e["last"]+1))
                    cursor = e["last"]
                    continue
                cursor += 1
                assert e["seq"] == cursor
                result = e.get("result", e.get("reason"))
                assert result
                counted[result] += 1
                if result in ("timeout", "callback_error", "invalidated", "cancelled"):
                    unknown.append(cursor)
                if e["event"] == "expired" or result == "quarantined":
                    eligible.append(cursor)
                # Separate container: completion may precede the callback's actual exit.
                reports[key][cursor] = (returned, result)
            assert sum(counted.values()) == cursor
            results[key] = dict(counts=dict(counted), gaps=gaps, unknown=unknown, eligible=eligible)

        reports = {k: {} for k in TOPICS}
        for key, (topic, schema, depth) in TOPICS.items():
            body = make_body(key)
            if mode in ("cold", "warm") or (mode == "bounded" and key == "slow"):
                cls = Recoverable if mode == "bounded" else Callbacks
                w = await stack.enter_async_context(cls(
                    hub, key, topic, schema, body, capacity=depth, timeout_ms=20))
                workers[key] = w
                reader = w._reader
            else:
                reader = hub.join(key, topic, schema, depth)
            probe(reader, times[key])
            tasks.append(asyncio.create_task(consume(key, reader, body)))
        setup = clock()
        if mode == "warm":
            for w in workers.values():
                w._thread = await asyncio.get_running_loop().run_in_executor(
                    w._pool, threading.current_thread)
        grant = clock()
        receipt = await hub.start(path)
        sealed = clock()
        await asyncio.gather(*tasks)
        consumed = clock()
        await stack.aclose()
        stopped = clock()
        assert not any(t.name.startswith("rove-local") for t in threading.enumerate())
        history_B = recovered = history_ns = 0
        if mode == "bounded":
            w = workers["slow"]
            t = clock()
            rows = w.recover(path)
            history_ns = clock()-t
            assert [r["seq"] for r in rows] == results["slow"]["eligible"]
            assert all(r["event"] == "history" and r["kind"] == 1 and
                       r["seq"] not in results["slow"]["unknown"] for r in rows)
            recovered = len(rows)
            history_B = path.stat().st_size + sum(len(rn.encode(r)) for r in rows)
    total = clock()-begin
    cpu = time.process_time_ns()-cpu
    raw = path.read_bytes()
    assert len(list(rn.history(iter(raw.splitlines(True))))) == 96
    assert raw == (root / "plain-False-0").read_bytes()
    for k, records in times.items():
        samples = []
        for seq, stamps in records.items():
            offered, take, *work = stamps
            returned, status = reports[k][seq]
            assert len(work) in (0, 2)
            dispatch, body, confirm = (work[0]-take, work[1]-work[0], returned-work[1]) if work else (None,)*3
            # Negative return offset means the timeout preceded actual completion.
            samples.append([seq, status, take-offered, dispatch, body, confirm, returned-offered])
        results[k]["samples"] = samples
        results[k]["eligible"] = len(results[k]["eligible"])
    out = dict(platform=sys.platform, mode=mode, paced=paced, rep=rep, readers=results,
               discovery=discovered-begin, setup=setup-discovered, warm=grant-setup,
               seal=sealed-grant, drain=consumed-sealed, shutdown=stopped-consumed,
               elapsed=total, cpu=cpu, archive_B=len(raw), pipe_B=receipt["rx_B"]+receipt["tx_B"],
               sha256=receipt["sha256"], recovered=recovered, history_B=history_B, history_ns=history_ns)
    print(json.dumps(out, separators=(",", ":")), flush=True)


async def main(exe, root):
    for paced in (False, True):
        for rep in range(3):
            for mode in MODES[rep:] + MODES[:rep]:
                await trial(exe, root, mode, paced, rep)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        asyncio.run(asyncio.wait_for(main(sys.argv[1], Path(tmp)), 90))
