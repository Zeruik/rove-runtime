# SPDX-License-Identifier: MIT
"""Real local RN1 vs RGD1 subprocesses plus malformed stream probes."""
import asyncio
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import rove_graph as g
import rove_node as rn
import rove_session as session

PY = [sys.executable,"-I","-B"]
ALL = {"/lab/temp":("temperature/1",rn.Intent()),"/lab/humidity":("humidity/1",rn.Intent()),
       "/lab/batch":("batch/1",rn.Intent())}


async def edges(exe, root):
    async with g.Graph(exe) as graph:
        assert [t.kind for t in await graph.list_only()]==[2,3,1]
        assert graph.tx==5
    async with g.Graph(exe) as graph:
        bad = root/"mismatch"
        try:
            await anext(graph.subscribe({"/lab/temp":("temperature/2",rn.Intent())},bad))
        except ValueError as error:
            assert str(error)=="subscription_mismatch"
        else:
            raise AssertionError("mismatch")
        assert not bad.exists() and graph.tx==0
    async with g.Graph(exe) as graph:
        path = root/"cancel"
        stream = graph.subscribe(ALL,path)
        assert (await anext(stream))["state"]=="active"
        assert (await anext(stream))["event"]=="measurement"
    assert graph.archive.closed and graph.child.returncode is not None
    assert not path.read_bytes().splitlines()[-1].startswith(b"END ")
    await stream.aclose()
    # Local closure must never synthesize a remote terminal state.
    async with g.Graph(exe) as graph:
        stream = graph.subscribe({"/lab/temp":("temperature/1",rn.lab(True).intents[1])},
                                 root/"midbatch")
        await anext(stream)
        assert (await anext(stream))["event"]=="measurement"
        await graph.close()
        assert not graph.remote_closed
        try:
            await anext(stream)
        except ValueError as exc:
            assert str(exc)=="session_cancelled"
        else:
            raise AssertionError("hint after close")
    graph = g.Graph(sys.executable)
    graph.args = ["-I","-B","-c",
                  "import sys,time;sys.stdout.reconfigure(newline='\\n');print('RGD1 /lab/source configured sim_ns 1');"
                  "print('TOPIC /lab/temp 1 temperature/1 mC 1',flush=True);"
                  "sys.stdin.buffer.readline();time.sleep(5)"]
    async with graph:
        stream = graph.subscribe({"/lab/temp":ALL["/lab/temp"]},root/"waiting")
        pending = asyncio.create_task(anext(stream))
        while not graph._reading.locked():
            if pending.done():
                await pending
            await asyncio.sleep(0.001)
        await asyncio.wait_for(graph.close(),2)
        try:
            await pending
        except ValueError as exc:
            assert str(exc)=="session_cancelled"
        else:
            raise AssertionError("delivery during close")
        assert graph.archive.closed and not graph.remote_closed
    async with g.Graph(exe) as graph:
        path = root/"revoked"
        seen = []
        requests = {t.name:(t.schema,rn.lab(True).intents[t.kind]) for t in graph.topics.values()}
        async for event in graph.subscribe(requests,path):
            if event.get("kind")==1:
                seen.append(event["event"])
                graph.revoke("/lab/temp")
        assert seen==["measurement"] and event["state"]=="complete"
        assert len(list(rn.history(path.read_bytes().splitlines(True))))==96
    async with g.Graph(exe) as graph:
        path = root/"selected"
        async for event in graph.subscribe({"/lab/humidity":ALL["/lab/humidity"]},path):
            assert event.get("kind",2)==2
        assert event["state"]=="complete"
    assert graph.complete and not graph.cancelled and graph.remote_closed


def faults(exe, root):
    # Inject malformed producer stdout using an independent local child.
    raw = sp.check_output([exe,"--pause"],input=b"RECORD RN1\n",timeout=10)
    body = raw[:raw.rindex(b"END ")]
    cases = [(b"RGD1 ",b"RGD2 "), (b"humidity/1",b"humidity/2"),
             (b"m%RH",b"mC"), (b"/lab/humidity",b"/lab/temp"),
             (b"RN1 lab 1 31 300000000 ",b"RN1 lab 1 31 296000000 "),
             (b"STATE 2",b"STATE 3"), (b"295000000",b"1"),
             (b"STATE 3 active 299000000\n",b""), (b"STATE 4 closed 592000000\n",b"")]
    for i,(a,b) in enumerate(cases+[(b"END ",b"")]):
        assert a in raw
        changed = body.replace(a,b,1)
        payload = changed + (f"END {zlib.crc32(changed)}\n".encode() if a!=b"END " else b"")
        async def one():
            graph = g.Graph(sys.executable)
            graph.args = ["-I","-B","-c","import sys;sys.stdout.buffer.write("+repr(payload)+
                          ");sys.stdout.flush();sys.stdin.buffer.readline()"]
            path = root/f"fault-{i}"
            try:
                async with graph:
                    async for e in graph.subscribe(ALL,path):
                        assert e["event"]!="receipt"
            except ValueError:
                assert not path.exists() or not path.read_bytes().splitlines()[-1].startswith(b"END ")
                return
            raise AssertionError(i)
        asyncio.run(one())
    return len(cases)+1


def arm(mode,exe,root):
    path = root/(mode+".rn1")
    events = root/(mode+".jsonl")
    start = time.perf_counter_ns()
    with events.open("xb") as output:
        if mode=="plain":
            receipt = session.run(exe,path,rn.Node({k:rn.Intent() for k in rn.FIELDS}),output)
            output.write(rn.encode(receipt))
            rx,tx = receipt["pipe_B"],0
        else:
            async def collect():
                async with g.Graph(exe,pause=mode=="paused") as graph:
                    config = rn.lab(mode in ("assist","paused")).intents
                    requests = ALL if mode=="graph" else {
                        t.name:(t.schema,config[t.kind]) for t in graph.topics.values()}
                    async for event in graph.subscribe(requests,path):
                        output.write(rn.encode(event))
                        output.flush()
                    return graph.rx,graph.tx
            rx,tx = asyncio.run(collect())
    print(json.dumps(dict(mode=mode,rx_B=rx,tx_B=tx,reader_ns=time.perf_counter_ns()-start,
                          reader_cpu_ns=time.process_time_ns(),reader_peak_B=session.peak())))


def test(plain,exe,root):
    asyncio.run(edges(exe,root))
    count = faults(exe,root)
    cmd = PY+[str(ROOT/"tools"/"rove_graph.py"),str(exe)]
    topics = [json.loads(row) for row in sp.check_output(cmd,timeout=15).splitlines()]
    assert [t["name"] for t in topics]==["/lab/humidity","/lab/batch","/lab/temp"]
    selected = root/"cli.rn1"
    run = cmd+["--record",str(selected),"--topic","/lab/humidity"]
    denied = sp.run(run+["temperature/1"],capture_output=True,timeout=15)
    assert denied.returncode and b"subscription_mismatch" in denied.stderr and not selected.exists()
    view = [json.loads(row) for row in sp.check_output(run+["humidity/1"],timeout=15).splitlines()]
    assert len([r for r in view if r.get("kind")==2])==30
    assert len(view)==33 and view[-1]["state"]=="complete"
    assert len(list(rn.history(selected.read_bytes().splitlines(True))))==96
    runs = []
    for mode in ["plain","graph","notify","assist","paused"]:
        start = time.perf_counter_ns()
        proc = sp.run(PY+[__file__,mode,plain if mode=="plain" else exe,root],capture_output=True,timeout=30)
        wall = time.perf_counter_ns()-start
        assert proc.returncode==0,proc.stderr
        stats = json.loads(proc.stdout)
        archive = (root/(mode+".rn1")).read_bytes()
        raw = (root/(mode+".jsonl")).read_bytes()
        rows = [json.loads(line) for line in raw.splitlines()]
        assert rows[-1]["state"]=="complete"
        obs = [r for r in rows if r["event"] in ("measurement","late")]
        if mode=="plain":
            baseline = archive,obs
        assert baseline==(archive,obs) and len(obs)==96
        assert sum(r["event"]=="measurement" for r in obs)==90
        groups = {event:sum(r["event"]==event for r in rows)
                  for event in ("measurement","late","notify","hint","correction","invalid","state")}
        if mode in ("plain","graph","notify"):
            assert groups["hint"]==0
        if mode=="paused":
            assert any(r.get("reason")=="paused" and r["seq"]==30 for r in rows)
            assert not any(r["event"]=="correction" and r["seq"]==30 for r in rows)
        if mode=="assist":
            assert groups["correction"]==55 and groups["notify"]==15
        stats.update(groups=groups,archive_B=len(archive),events_B=len(raw),
                     logical_B=len(archive)+len(raw)+stats["rx_B"]+stats["tx_B"],
                     diagnostics_B=len(proc.stderr)+len(proc.stdout),wall_ns=wall)
        runs.append(stats)
    print(json.dumps(dict(platform=sys.platform,malformed=count,history_sha=hashlib.sha256(archive).hexdigest(),
                          runs=runs)))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if len(sys.argv)==4:
        arm(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
    else:
        with tempfile.TemporaryDirectory(dir="build/rgd") as d:
            test(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),Path(d).resolve())
