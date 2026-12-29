# SPDX-License-Identifier: MIT
"""Run against the extracted observation package, using its own C++ producer."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if (ROOT / "rove_observation").is_dir():
    import rove_observation as sdk
else:
    from tools import observation_entry as sdk

T = ("/room/temp", "temperature/1")
H = ("/room/humidity", "humidity/1")


def rejected(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("unexpected acceptance")


async def drain(reader):
    rows = []
    while True:
        event = await reader.read()
        if event["event"] == "end":
            return rows
        rows.append(event)


async def check(exe, root):
    assert sdk.API_VERSION == 1
    async with sdk.Session(exe) as idle:
        first = idle.subscribe("first", *T)
        pending = asyncio.create_task(first.read())
        await asyncio.sleep(0)
    err, = await asyncio.wait_for(asyncio.gather(pending, return_exceptions=True), 1)
    assert isinstance(err, ValueError) and str(err) == "source_incomplete"
    rejected(lambda: idle.start(root/"not-started"))
    path = root/"plain.rn1"
    async with sdk.Session(exe) as session:
        assert session.topics[T[0]].schema == T[1]
        rejected(lambda: session.subscribe("bad", T[0], H[1]))
        temp = session.subscribe("room", *T)
        humidity = session.subscribe("humidity", *H)
        cancelled = session.subscribe("gone", *T)
        waiter = asyncio.create_task(cancelled.read())
        await asyncio.sleep(0)
        cancelled.stop(revoke=True)
        failure, = await asyncio.gather(waiter, return_exceptions=True)
        assert isinstance(failure, ValueError) and str(failure) == "revoked"
        rejected(lambda: session.subscribe("gone", *T))
        session.start(path)
        t, h, receipt = await asyncio.gather(drain(temp), drain(humidity), session.finish())
        assert [e["seq"] for e in t] == list(range(1, 7))
        assert t[3]["event"] == "expired" and t[3]["reason"] == "source_late"
        assert "row" not in t[3]
        assert [e["row"]["value"] for e in t if e["event"] == "observation"] == [
            21000, 21100, 21200, 21400, 21500]
        assert [e["row"]["value"] for e in h] == [45000, 45100, 45200]
        assert receipt["counts"] == {1: 6, 2: 3}
    rejected(lambda: session.subscribe("after", *T))
    raw = path.read_bytes()
    assert len(sdk.history(path, expected_sha256=receipt["sha256"])) == 9
    rejected(lambda: sdk.history(path, expected_sha256="0"*64))
    broken = root/"broken"
    broken.write_bytes(raw[:-1])
    rejected(lambda: sdk.history(broken))
    try:
        async with sdk.Session(exe) as session:
            r = session.subscribe("reader", *T)
            session.start(path)
            await r.read()
    except FileExistsError:
        pass
    else:
        raise AssertionError("existing archive accepted")
    assert path.read_bytes() == raw
    try:
        async with sdk.Session(exe) as session:
            session.start(root/"partial")
    except ValueError as exc:
        assert str(exc) == "session_incomplete"
    else:
        raise AssertionError("early exit accepted")

    entered = []
    def slow(event, token):
        entered.append(event["seq"])
        time.sleep(.08)

    async with sdk.Session(exe) as session:
        normal = session.subscribe("normal", *T)
        second = root/"isolate.rn1"
        async with session.isolate("slow", *T, slow, capacity=1, timeout_ms=20) as worker:
            rejected(lambda: worker.recover(path))
            normal_task = asyncio.create_task(drain(normal))
            session.start(second)
            events = [e async for e in worker]
            assert (await session.finish()) == receipt
            assert [e["event"] for e in await normal_task] == [e["event"] for e in t]
        recovered = worker.recover(second)
        assert [e["seq"] for e in recovered] == list(range(2, 7))
        assert all(e["event"] == "history" and e["seq"] not in entered for e in recovered)
        assert second.read_bytes() == raw
        assert events[0]["result"] in ("timeout", "invalidated")
        if events[0]["result"] == "timeout":
            assert worker.unknown_seq == 1
        cursor = 1
        for event in events[1:-1]:
            if event["event"] == "gap":
                assert event["first"] == cursor + 1
                assert sum(event["causes"].values()) == event["last"] - cursor
                cursor = event["last"]
            else:
                assert event["seq"] == cursor + 1
                assert event["event"] == "expired" or event.get("result") == "quarantined"
                cursor += 1
        assert events[-1]["event"] == "end" and cursor == events[-1]["through"] == 6
        assert not any(t.name.startswith("rove-local") for t in threading.enumerate())
    print(json.dumps(dict(temperature=5, humidity=3, expired=1, archived=9,
                          slow_first=events[0]["result"], slow_entered=entered,
                          slow_unknown=worker.unknown_seq, historical=len(recovered),
                          gaps=[e["causes"] for e in events if e["event"] == "gap"])))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=".") as folder:
        asyncio.run(asyncio.wait_for(check(sys.argv[1], Path(folder)), 15))
