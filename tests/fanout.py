# SPDX-License-Identifier: MIT
"""Reproducible single-loop reader schedules against real local RGD1 processes."""
import asyncio
from collections import Counter
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from rove_graph import Graph, rn
from rove_fanout import Fanout

TEMP = ("/lab/temp", "temperature/1")
RH = ("/lab/humidity", "humidity/1")


def rejects(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("operation accepted")


async def refused(coro, reason):
    try:
        await coro
    except ValueError as exc:
        assert str(exc) == reason, exc
        return
    raise AssertionError("read accepted")


async def drain(reader, events):
    while True:
        e = await reader.read()
        events.append(e)
        if e["event"] == "end":
            return


def check(events, ref, kind):
    seq = []
    totals = Counter()
    for e in events:
        assert e["kind"] == kind
        tag = e["event"]
        if tag == "gap":
            seq.extend(range(e["first"], e["last"] + 1))
            assert sum(e["causes"].values()) == e["last"] - e["first"] + 1
            totals.update(e["causes"])
        elif tag in ("observation", "expired"):
            seq.append(e["seq"])
            row = ref[kind, e["seq"]]
            if tag == "observation":
                assert row == e["row"] and row["event"] == "measurement"
                assert e["at"] - row["capture"] < rn.Intent().age
                totals["live"] += 1
            else:
                assert "row" not in e and e["at"] - row["capture"] >= rn.Intent().age
                totals[e["reason"]] += 1
        else:
            assert tag in ("end", "detached")
    assert events[-1]["event"] == "end"
    assert seq == [s for k, s in ref if k == kind]
    return dict(totals)


async def main(exe, root):
    # Launch and close in adjacent event loop turns, before spawn has returned.
    graph = Graph(exe)
    opening = asyncio.create_task(graph.__aenter__())
    await asyncio.sleep(0)
    await refused(graph.__aenter__(), "single_session")
    await graph.close()
    await refused(opening, "session_cancelled")
    assert graph.child.returncode is not None
    async with Graph(exe) as graph:
        pre = Fanout(graph)
        await refused(graph.list_only(), "recorder_reserved")
        await refused(anext(graph.subscribe({}, root / "reserved")), "recorder_reserved")
        waiting = pre.join("pre", *TEMP)
        for i in range(15):
            pre.join(f"other{i}", *RH)
        rejects(lambda: pre.join("extra", *RH))
        task = pre.start(root / "unused")
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        await refused(waiting.read(), "source_incomplete")
        assert not (root / "unused").exists()
    plain, ref = [], {}
    async with Graph(exe, pause=True) as graph:
        requests = {t.name: (t.schema, rn.Intent()) for t in graph.topics.values()}
        async for e in graph.subscribe(requests, root / "baseline"):
            plain.append(e)
            if "kind" in e:
                ref[e["kind"], e["seq"]] = e
    assert len(ref) == 96 and sum(e["event"] == "measurement" for e in ref.values()) == 90
    archive = root / "fanout"
    groups = {name: [] for name in ("fast", "humidity", "batch", "slow", "resume", "stalled")}
    async with Graph(exe, pause=True) as graph:
        hub = Fanout(graph)
        fast = hub.join("fast", *TEMP, 1)
        slow = hub.join("slow", *TEMP, 2)
        mobile = hub.join("resume", *TEMP)
        stuck = hub.join("stalled", *TEMP, 1)
        rejects(lambda: hub.join("fast", *TEMP))
        rejects(lambda: hub.join("bad", TEMP[0], RH[1]))
        rejects(lambda: hub.join("bad", *TEMP, 65))
        cancelled = hub.join("cancel", *RH)
        waiter = asyncio.create_task(cancelled.read())
        await asyncio.sleep(0)
        await refused(cancelled.read(), "concurrent_read")
        revocation = cancelled.stop(revoke=True)
        await refused(waiter, "revoked")
        rejects(lambda: hub.join("cancel", *RH))
        tasks = [asyncio.create_task(drain(hub.join(key, t.name, t.schema, 1), groups[key]))
                 for key, t in (("humidity", graph.kinds[2]), ("batch", graph.kinds[3]))]
        source = hub.start(archive)
        while True:
            e = await fast.read()
            groups["fast"].append(e)
            if e["event"] == "end":
                break
            n = e["seq"]
            if n % 5 == 0:
                for _ in range(3):
                    groups["slow"].append(await slow.read())
            if n <= 5 or n > 10:
                other = await mobile.read()
                if n == 1:
                    other["row"]["value"] = -1
                    assert e["row"]["value"] == 20000
                    other["row"]["value"] = 20000
                groups["resume"].append(other)
            if n == 2:
                rejects(lambda: graph.revoke(TEMP[0]))
            if n == 5:
                old = mobile
                groups["resume"].append(old.stop())
            if n == 10:
                rejects(lambda: hub.join("resume", *RH))
                mobile = hub.join("resume", *TEMP)
                await refused(old.read(), "detached")
                rejects(old.stop)
                gap = await mobile.read()
                assert (gap["generation"], gap["first"], gap["last"]) == (2, 6, 10)
                groups["resume"].append(gap)
        receipt = await source
        await asyncio.gather(*tasks)
        for name, reader in (("slow", slow), ("resume", mobile), ("stalled", stuck)):
            await drain(reader, groups[name])
        await refused(fast.read(), "reader_finished")
        rejects(lambda: hub.join("new", *TEMP))
    assert receipt == plain[-1] and archive.read_bytes() == (root / "baseline").read_bytes()
    stats = {key: check(events, ref, {"humidity": 2, "batch": 3}.get(key, 1))
             for key, events in groups.items()}
    assert sum(stats[k]["live"] for k in ("fast", "humidity", "batch")) == 90
    assert stats["slow"]["overflow"] == 36 and stats["resume"]["offline"] == 5
    assert stats["stalled"] == {"overflow": 58, "paused": 1, "closed": 1}
    history = hub.history(archive, 1, 6, 10)
    assert len(history) == 5
    for row in history:
        assert row["event"] == "history"
        assert all(row[k] == ref[1, row["seq"]][k] for k in ("capture", "visible", "value", "unit"))
    bad = root / "corrupt"
    bad.write_bytes(archive.read_bytes().replace(b"20000\n", b"20001\n", 1))
    rejects(lambda: hub.history(bad, 1, 6, 10))
    # A fresh process starts a distinct sequence namespace. Abort with queued data.
    async with Graph(exe) as graph:
        new = Fanout(graph)
        assert new.session != hub.session
        first = new.join("resume", *TEMP)
        waiting = new.join("waiting", *TEMP)
        queued = new.join("queued", *TEMP)
        source = new.start(root / "partial")
        row = await first.read()
        assert row["seq"] == 1 and row["generation"] == 1 and row["session"] == new.session
        assert queued.stop()["missing"] == {"detached": 1}
        again = new.join("queued", *TEMP)
        assert (await again.read())["causes"] == {"detached": 1}
        again.stop(revoke=True)
        rejects(lambda: new.join("queued", *TEMP))
        source.cancel()
        try:
            await source
        except asyncio.CancelledError:
            pass
        await refused(waiting.read(), "source_incomplete")
        rejects(lambda: new.history(root / "partial", 1, 1, 1))
    size = archive.stat().st_size
    cost = lambda rows: sum(len(rn.encode(e)) for e in rows)
    common = receipt["rx_B"] + receipt["tx_B"] + size
    delivery = {k: cost(v) for k, v in groups.items()}
    print(json.dumps(dict(platform=sys.platform, archive_B=size, sha256=receipt["sha256"],
                          pipe_B=common-size, ordinary_B=common+cost(plain), readers_B=delivery,
                          receipt_B=cost([receipt]), revoke_B=cost([revocation]),
                          history_read_B=size, history_rows_B=cost(history),
                          multi_B=common+sum(delivery.values())+cost([receipt, revocation])+size+cost(history),
                          outcomes=stats, recovered=[6, 10], restart_first=1), sort_keys=True))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        asyncio.run(asyncio.wait_for(main(sys.argv[1], Path(tmp)), 15))
