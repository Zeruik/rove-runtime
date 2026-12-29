# SPDX-License-Identifier: MIT
"""Probe bounded history admission, early read, failed callbacks and tamper handling."""
import asyncio
from dataclasses import replace
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tools"))
from rove_local import Graph, Fanout
from rove_recovery import Recoverable


def reject(fn, reason=None):
    try:
        fn()
    except ValueError as exc:
        assert not reason or str(exc) == reason
        return
    raise AssertionError("accepted")


async def check(exe, root):
    async with Graph(exe, pause=True) as graph:
        hub = Fanout(graph)
        invoked = set()

        def fail(e, token):
            invoked.add(e["seq"])
            raise ValueError("fixture")

        def new(owner):
            return Recoverable(owner, "probe", "/lab/temp", "temperature/1",
                               fail, capacity=1, timeout_ms=500)

        topics = dict(graph.topics)
        topics["/lab/humidity"] = replace(topics["/lab/humidity"], count=3000)
        oversized = SimpleNamespace(_graph=SimpleNamespace(topics=topics), _state="ready", _slots={})
        reject(lambda: new(oversized), "history_archive_limit")
        archive = root/"archive"
        async with new(hub) as worker:
            reject(lambda: worker.recover(archive), "reader_not_settled")
            task = hub.start(archive)
            async for e in worker:
                assert e.get("result") != "ok"
            await task
            reject(lambda: worker.recover(archive), "reader_not_settled")
        rows = worker.recover(archive)
        assert invoked and not invoked.intersection(row["seq"] for row in rows)
        assert all(r["event"] == "history" for r in rows)
        bad = root/"bad"
        bad.write_bytes(archive.read_bytes().replace(b"20000\n", b"20001\n", 1))
        reject(lambda: worker.recover(bad))
        assert rows == worker.recover(archive)
        print("PASS bounded history, failed callback exclusion, seal and corruption")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        asyncio.run(asyncio.wait_for(check(sys.argv[1], Path(tmp)), 10))
