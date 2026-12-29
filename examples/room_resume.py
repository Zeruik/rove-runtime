# SPDX-License-Identifier: MIT
"""RSC1. A surviving local SDK owner and two finite trusted callback processes."""
import argparse
import asyncio
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"examples"))
from room_lifecycle import Session, Subscription, history, BODY, check

BASE = ROOT/"build"/"room-resume"
PIN = "820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"


def binary(name):
    path = ROOT/(name+(".exe" if sys.platform=="win32" else ""))
    check(path.resolve()==path and path.is_file(), "compile_fixed_examples")
    return path


class Callback:
    def __init__(self, sid, generation, evidence):
        self.prefix = f"{sid} {generation}"
        self.mode = evidence
        self.total = self.size = 0
        self.proc = None

    async def send(self, text):
        data = (text+"\n").encode("ascii")
        self.proc.stdin.write(data)
        self.size += len(data)
        await self.proc.stdin.drain()

    async def expect(self, text):
        line = await asyncio.wait_for(self.proc.stdout.readline(), 4)
        check(line == (text+"\n").encode("ascii"), "wrong_callback_identity")
        self.size += len(line)

    async def open(self):
        self.proc = await asyncio.create_subprocess_exec(
            str(binary("consumer")), stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE, limit=160)
        hello = f"{self.prefix} {int(self.mode)}"
        await self.send(hello)
        await self.expect("READY "+hello)

    async def consume(self, event):
        n, value = event["seq"], event["row"]["value"]
        check(f'{event["session"]} {event["generation"]}' == self.prefix, "stale")
        key = f"{self.prefix} {n}"
        await self.send(f"{key} {value}")
        await self.expect("ENTER "+key)
        if n == 2:
            check(await asyncio.wait_for(self.proc.wait(),4)==37, "expected_interruption")
            check(not await self.proc.stdout.read(1), "unexpected_receipt")
            return False
        if self.mode:
            self.total += value
            await self.expect(f"DONE {key} {self.total}")
        return True

    async def close(self):
        if self.proc:
            self.proc.stdin.close()
            try:
                await asyncio.wait_for(self.proc.wait(), 3)
            except asyncio.TimeoutError:
                self.proc.kill()
                await self.proc.wait()
                raise


async def run(*, rejoin=False, evidence=False):
    check(type(rejoin) is bool and type(evidence) is bool, "flags")
    check(BASE.resolve()==BASE, "bad_root")
    BASE.mkdir(parents=True, exist_ok=True)
    times, entered, expired, missing, humidity = {}, [], [], [], []
    workers = []
    async with Session(binary("paced")) as owner:
        temp = Subscription(owner,"temperature",1,receipts=evidence,capacity=2)
        rh = Subscription(owner,"humidity",2,capacity=2)
        sid = temp.session_id
        archive = BASE/(sid+".rn1")
        gap_seen = asyncio.Event()

        async def read_humidity():
            while True:
                e = await rh.read()
                if e["event"]=="end":
                    return
                check(e["event"]=="observation", "humidity_loss")
                humidity.append(e["seq"])
                if e["seq"] == 2:
                    times["humidity2"] = perf_counter_ns()-start
                    gap_seen.set()

        async def read_temperature():
            while True:
                event = await temp.read()
                tag = event["event"]
                if tag=="end":
                    return
                if tag=="gap":
                    missing.append([event["first"],event["last"],event["causes"]])
                    continue
                if tag=="expired":
                    expired.append(event["seq"])
                    continue
                check(tag=="observation", "unexpected")
                done = await workers[-1].consume(event)
                entered.append([event["generation"],event["seq"]])
                if done:
                    if evidence:
                        check(temp.confirm(event["ticket"])=="confirmed", "bad_receipt")
                    continue
                times["exit"] = perf_counter_ns()-start
                # C++ waits twice for 500 ms after a grant sent strictly after start.
                check(times["exit"] < 1000000000, "exit_window_missed")
                if not rejoin:
                    temp.cancel()
                    return
                temp.detach()
                await asyncio.wait_for(gap_seen.wait(), 4)
                workers.append(Callback(sid,2,evidence))
                await workers[-1].open()
                temp.reconnect()
                times["rejoined"] = perf_counter_ns()-start
                check(times["exit"] < times["humidity2"] < times["rejoined"] < 1500000000,
                      "rejoin_window_missed")
                if evidence:
                    check(temp.confirm(event["ticket"])=="stale", "old_receipt")

        tasks = []
        try:
            workers.append(Callback(sid,1,evidence))
            await workers[0].open()
            start = perf_counter_ns()
            owner.start(archive)
            tasks = [asyncio.create_task(f()) for f in (read_humidity,read_temperature)]
            await asyncio.gather(*tasks)
            receipt = await owner.finish()
            times["complete"] = perf_counter_ns()-start
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await asyncio.gather(*(w.close() for w in workers))
        check(receipt["sha256"]==BODY and receipt["counts"]=={1:6,2:3}, "source")
        if rejoin:
            check(workers[1].proc.returncode==0 and not await workers[1].proc.stdout.read(1), "tail")
            check(missing==[[3,3,{"offline":1}]] and expired==[4], "gap_or_expiry")
        check(humidity==[1,2,3] and entered==([[1,1],[1,2],[2,5],[2,6]] if rejoin
                                              else [[1,1],[1,2]]), "delivery")
    rows = history(archive,expected_sha256=BODY)
    check(len(rows)==9 and sha256(archive.read_bytes()).hexdigest()==PIN, "history")
    outcomes = None
    if evidence:
        outcomes = [[t.generation,t.seq,v] for t,v in temp.results().items()]
        check(outcomes==[[g,n,"unknown" if n==2 else "confirmed"] for g,n in entered], "tickets")
    return dict(schema="RSC1",session=sid,entered=entered,tickets=outcomes,unknownInterrupted=2,
                rejoined=rejoin,humidity=humidity,missing=missing,expired=expired,
                cancelledTail=[] if rejoin else [3,4,5,6],historyRows=len(rows),
                readerState=temp.state,retry=False,hostNs=times,archive=PIN,
                sourcePipe=receipt["rx_B"]+receipt["tx_B"],consumerPipe=sum(w.size for w in workers),
                archiveIO=3*389,stored=389)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("--rejoin",action="store_true",help="authorize a fresh slot generation after the gap")
    p.add_argument("--evidence",action="store_true",help="check optional in-memory callback receipts")
    args = p.parse_args()
    try:
        report = asyncio.run(asyncio.wait_for(run(**vars(args)), 20))
        sys.stdout.buffer.write((json.dumps(report,separators=(",",":"))+"\n").encode())
    except (OSError, ValueError, asyncio.TimeoutError) as exc:
        print("RSC1 incomplete",str(exc) if isinstance(exc,ValueError) else type(exc).__name__,
              "No automatic retry.",file=sys.stderr)
        sys.exit(2)
