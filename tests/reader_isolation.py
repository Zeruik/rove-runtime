# SPDX-License-Identifier: MIT
"""One RGD1 producer, identical paused trace. Compare matched offer-to-return budgets."""
import asyncio
from collections import Counter
import json
from pathlib import Path
import sys
import tempfile
import time
import threading
from contextlib import AsyncExitStack

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from rove_graph import rn
from rove_local import Graph, Fanout, Callbacks

T = ("/lab/temp", "temperature/1")
H = ("/lab/humidity", "humidity/1")
BUDGET = 20_000_000
BLOCK = 0.100


async def arm(exe, archive, mode):
    async with Graph(exe, pause=True) as graph, AsyncExitStack() as stack:
        hub = Fanout(graph)
        results, tasks = {}, []
        blocks = []
        def consume(e, token):
            if mode != "ordinary" and e["seq"] == 1:
                blocks.append(time.perf_counter_ns())
                time.sleep(BLOCK)  # bounded, deliberately ignores timeout token
            e["row"]["value"] = -1  # cannot mutate other deliveries

        async def isolated(worker, key):
            records = results[key] = {}
            async for e in worker:
                if e["event"] == "end":
                    assert e["through"] == (30 if key == "humidity" else 60)
                    return
                if e["event"] == "gap":
                    assert e["first"] == len(records) + 1
                    assert sum(e["causes"].values()) == e["last"] - e["first"] + 1
                    # Do not infer per-sequence causes inside an aggregate gap.
                    results_gap.append([key, e["first"], e["last"], e["causes"]])
                    for seq in range(e["first"], e["last"]+1):
                        records[seq] = ("gap", None)
                else:
                    assert e["seq"] == len(records) + 1
                    records[e["seq"]] = (e.get("reason", e.get("result")), e.get("elapsed_ns"))

        async def inline(reader, key):
            results[key] = {}
            while True:
                if key == "slow":
                    e, offered, _ = await reader._take()
                else:
                    e = await reader.read_timed(20)
                if e["event"] == "end":
                    return
                assert e["event"] in ("observation", "expired")
                seq = e["seq"]
                if key == "slow" and e["event"] == "observation":
                    consume(e, None)
                elif e["event"] == "observation":
                    assert e["row"]["value"] > 0
                elapsed = time.perf_counter_ns() - offered if key == "slow" else e["elapsed_ns"]
                assert seq not in results[key]
                status = e.get("reason", "timeout" if elapsed >= BUDGET else "ok")
                results[key][seq] = (status, elapsed)

        results_gap = []
        if mode in ("isolated", "all_workers"):
            worker = await stack.enter_async_context(Callbacks(
                hub, "slow", *T, consume, capacity=2, timeout_ms=20))
            tasks.append(asyncio.create_task(isolated(worker, "slow")))
        else:
            tasks.append(asyncio.create_task(inline(hub.join("slow", *T, 2), "slow")))
        for key, topic in (("fast", T), ("humidity", H)):
            if mode == "all_workers":
                other = await stack.enter_async_context(Callbacks(
                    hub, key, *topic, lambda e, token: None, capacity=1, timeout_ms=20))
                tasks.append(asyncio.create_task(isolated(other, key)))
            else:
                tasks.append(asyncio.create_task(inline(hub.join(key, *topic, 1), key)))
        start = time.perf_counter_ns()
        cpu = time.process_time_ns()
        receipt = await hub.start(archive)
        await asyncio.gather(*tasks)
        await stack.aclose()
        assert len(blocks) == int(mode != "ordinary")
        wall, cpu = time.perf_counter_ns() - start, time.process_time_ns() - cpu
    rows = list(rn.history(iter(archive.read_bytes().splitlines(True))))
    assert len(rows) == 96
    info = {}
    for key, records in results.items():
        n = 30 if key == "humidity" else 60
        assert list(records) == list(range(1, n+1))
        delays = sorted(x for _, x in records.values() if x is not None)
        info[key] = dict(counts=dict(Counter(s for s, _ in records.values())),
                         timed=len(delays), p99_ns=max(delays, default=None))
    assert len(results["fast"]) == 60 and len(results["humidity"]) == 30
    if mode == "blocking":
        assert results["fast"][1][0] == "timeout"
    if mode in ("isolated", "all_workers"):
        assert results["slow"][1][0] == "timeout"
    return dict(gaps=results_gap, mode=mode, platform=sys.platform, readers=info, wall_ns=wall, cpu_ns=cpu,
                archive_B=archive.stat().st_size, pipe_B=receipt["rx_B"]+receipt["tx_B"],
                sha256=receipt["sha256"])


async def edges(exe, root):
    for mode in ("cancel", "uncooperative", "exception", "cancel_task", "generator", "deadline", "close"):
        entered, release = threading.Event(), threading.Event()
        def callback(e, token):
            entered.set()
            if mode == "exception":
                raise RuntimeError("fixture")
            if mode == "generator":
                return (i for i in range(2))
            if mode in ("uncooperative", "deadline", "close"):
                release.wait(.5)
            else:
                token.wait(.5)
        async with Graph(exe) as graph:
            hub = Fanout(graph)
            async with Callbacks(hub, "edge", *T, callback, capacity=2, timeout_ms=20 if mode == "deadline" else 400) as w:
                pending = asyncio.create_task(anext(w))
                source = hub.start(root/mode)
                while not entered.is_set():
                    assert not pending.done() or mode in ("exception", "generator")
                    await asyncio.sleep(0)
                if mode == "close":
                    closing = asyncio.create_task(graph.close())
                    await asyncio.sleep(0)
                    release.set()
                    assert (await pending)["result"] == "invalidated"
                    await closing
                    assert isinstance((await asyncio.gather(source, return_exceptions=True))[0], ValueError)
                    continue
                if mode == "deadline":
                    assert (await pending)["result"] == "timeout"
                    assert w.unknown_seq == 1 and w._thread.is_alive()
                    release.set()
                elif mode in ("exception", "generator"):
                    assert (await pending)["result"] == "callback_error"
                elif mode == "cancel_task":
                    pending.cancel()
                    await asyncio.gather(pending, return_exceptions=True)
                    assert w.unknown_seq == 1
                else:
                    w.cancel()
                    if mode == "uncooperative":
                        assert not await w.wait_closed(.005)
                        release.set()
                    assert (await pending)["result"] == "cancelled"
                w.cancel()
                assert await w.wait_closed() and not w._thread.is_alive()
                assert (await source)["counts"][1] == 60
        assert not any(t.name.startswith("rove-local") for t in threading.enumerate())


async def main(exe, root):
    for mode in ("ordinary", "blocking", "isolated", "all_workers"):
        row = await arm(exe, root/mode, mode)
        assert (root/mode).read_bytes() == (root/"ordinary").read_bytes()
        print(json.dumps(row, sort_keys=True), flush=True)
        if mode == "ordinary":
            baseline = row["readers"]
        if mode == "isolated":
            for k in ("fast", "humidity"):
                assert row["readers"][k]["counts"] == baseline[k]["counts"]
                assert row["readers"][k]["counts"].get("timeout", 0) == 0
    await edges(exe, root)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        asyncio.run(asyncio.wait_for(main(sys.argv[1], Path(tmp)), 20))
