# SPDX-License-Identifier: MIT
"""Trusted SDK lesson only. Fixed compiled room publisher and archive root."""
import argparse
import asyncio
from contextlib import AsyncExitStack
import json
from pathlib import Path
import sys
from time import perf_counter_ns,process_time_ns

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
if (ROOT/"rove_observation").is_dir():
    from rove_observation import Session,room_delivery as rd
else:
    from tools.observation_entry import Session
    from tools import room_delivery as rd


async def run(evidence=False,*,checkpoint=None,capacity=16):
    start,cpu=perf_counter_ns(),process_time_ns()
    exe=ROOT/("room.exe" if sys.platform=="win32" else "room")
    rd.check(exe.resolve()==exe and exe.is_file(),"missing_room")
    rd.check(rd.BASE.resolve()==rd.BASE,"bad_root")
    rd.BASE.mkdir(parents=True,exist_ok=True)
    async with Session(exe) as session, AsyncExitStack() as stack:
        sid=rd.identity(session)
        log=None
        archive=rd.BASE/(sid+".rn1")
        if evidence:
            log=await stack.enter_async_context(rd.Evidence(session,capacity=capacity))
            archive=log.root/"archive.rn1"
        slots={name:session.subscribe(name,t.name,t.schema,capacity=2 if name=="lagging" else 6)
               for name,k in rd.SLOTS for t in session.topics.values() if t.kind==k}
        values={key:[] for key in slots}
        async def drain(name):
            sub=slots[name]
            while True:
                event=await sub.read()
                if log:
                    log.offer(event)
                if event["event"]=="end":
                    return
                if event["event"]!="observation":
                    continue
                if name=="humidity" and event["seq"]==2:
                    stop=sub.stop(revoke=True)
                    if log:
                        log.offer(stop)
                    return
                values[name].append(event["row"]["value"])
                if log and not (name=="ordinary" and event["seq"]==2):
                    log.processed(event)
                    if checkpoint and name=="ordinary" and event["seq"]==1:
                        await checkpoint(log)
        session.start(archive)
        await asyncio.gather(drain("ordinary"),drain("humidity"))
        receipt=await session.finish()
        await drain("lagging")
        rd.check(receipt["sha256"]==rd.BODY,"wrong_archive")
        readers=perf_counter_ns()-start
        status=await log.finish(receipt) if log else None
    return dict(session=sid,values=values,persistence=status,readerNs=readers,
                wallNs=perf_counter_ns()-start,pythonCpuNs=process_time_ns()-cpu,
                bytes=sum(p.stat().st_size for p in archive.parent.rglob("*") if p.is_file())
                      if evidence else archive.stat().st_size)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence",action="store_true")
    try:
        r=asyncio.run(run(parser.parse_args().evidence))
        print(json.dumps(r))
        if r["persistence"] and not r["persistence"]["complete"]:
            sys.exit("Incomplete evidence. No retry.")
    except (OSError,ValueError,TimeoutError) as exc:
        sys.exit("No verified completion. No retry. "+type(exc).__name__)
