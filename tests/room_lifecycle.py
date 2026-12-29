# SPDX-License-Identifier: MIT
"""Trusted room only. Run from a source tree or the unpacked Preview 2 overlay."""
import asyncio
from dataclasses import replace
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"examples"))
import room_lifecycle as api


def reject(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("accepted")


async def verify():
    exe = ROOT/("room.exe" if sys.platform == "win32" else "room")
    base = ROOT/"build"/"room-lifecycle"
    assert exe.resolve() == exe and exe.is_file() and base.resolve() == base
    base.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as tmp:
        a, b = Path(tmp)/"a.rn1", Path(tmp)/"b.rn1"
        async with api.Session(exe) as s:
            x = api.Subscription(s,"x",1,receipts=True)
            slow = api.Subscription(s,"lag",1,capacity=1,receipts=True)
            other = api.Subscription(s,"other",2)
            blocked = asyncio.create_task(other.read())
            await asyncio.sleep(0)
            other.cancel()
            assert other.cancel()=="duplicate"
            try:
                await asyncio.wait_for(blocked, 2)
            except ValueError:
                pass
            else:
                raise AssertionError("cancel")
            reject(other.reconnect)
            cancelled = api.Subscription(s,"wait",2)
            task = asyncio.create_task(cancelled.read())
            await asyncio.sleep(0)
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            assert cancelled.state=="unknown"
            s.start(a)
            key = (await x.read())["ticket"]
            assert key.session==x.session_id
            assert other.confirm(key)=="disabled"
            for bad in [replace(key,kind=2), replace(key,reader="lag"),replace(key,seq=True)]:
                assert x.confirm(bad)=="wrong_owner"
            assert x.confirm(replace(key,seq=2))=="not_delivered"
            assert x.confirm(key)=="confirmed" and x.confirm(key)=="duplicate"
            pending = (await x.read())["ticket"]
            x.detach()
            assert x.confirm(pending)=="inactive"
            x.reconnect()
            assert x.confirm(pending)=="stale"
            assert x.confirm(replace(pending,generation=2))=="not_delivered"
            await s.finish()
            assert (await slow.read())["event"]=="gap"
            while (await slow.read())["event"]!="end":
                pass
            while (await x.read())["event"]!="end":
                pass
            assert x.results()[pending]=="unknown"
            reject(x.reconnect)
        async with api.Session(exe) as s:
            y = api.Subscription(s,"x",1,receipts=True)
            s.start(b)
            current = (await y.read())["ticket"]
            assert y.confirm(key)=="wrong_owner" and y.confirm(pending)=="wrong_owner"
            await s.finish()
        assert y.state=="unknown" and y.confirm(current)=="inactive"
        assert y.results()[current]=="unknown"
        assert a.read_bytes()==b.read_bytes()
        rows = api.history(a,expected_sha256=api.BODY)
        assert len(rows)==9 and x.confirm(rows[0])=="wrong_owner"
        b.write_bytes(b.read_bytes()[:-5])
        reject(lambda:api.history(b,expected_sha256=api.BODY))
    plain = await api.lesson()
    assert plain["receipts"]==[None,None] and plain["readerStates"]==["closed","closed"]
    assert plain["archiveBytes"]==389 and plain["historyRows"]==9
    assert [event for event in plain["trace"] if event[2]=="expired"]==[(1,1,"expired",4)]
    assert [len(v) for v in plain["values"].values()]==[5,3]
    print(sys.platform, "RSL1 ordinary 8/9, 1 expired, 9 historical, stale/session/cancel/gap/truncation OK")


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    asyncio.run(asyncio.wait_for(verify(), 20))
