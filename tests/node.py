# SPDX-License-Identifier: MIT
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import rove_node as rn


def peak():
    if sys.platform != "win32":
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
    import ctypes as c
    counters = (c.c_size_t*9)()
    counters[0] = c.sizeof(counters)
    assert c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1), c.byref(counters), c.sizeof(counters))
    return counters[1]


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("expected rejection")


def edges():
    first = b"RN1 lab 1 1 0 1000000 21000\n"
    n = rn.lab(True)
    n.feed(first)
    assert n.advance(13999999) == []
    assert n.advance(14000000)[0]["reason"] == "expiry"
    reject(lambda: n.feed(first))
    reject(lambda: n.advance(1))
    reject(lambda: n.feed(b"RN1 lab 1 2 20000000 21000000 21000\n"))
    for part in (b"RN1", b"lab", b"1 1", b"21000"):
        reject(lambda: rn.decode(first.replace(part, b"bad")))
    n = rn.lab(True)
    n.feed(first)
    assert n.revoke(1)["event"] == "revoked"
    assert not n.feed(b"RN1 lab 1 2 10000000 11000000 21500\n")
    assert n.feed(b"RN1 lab 2 1 10000000 11000000 50000\n")[0]["kind"] == 2
    assert not n.close()
    assert rn.lab().feed(b"RN1 lab 1 1 0 8000000 21000\n")[0]["event"] == "late"
    n = rn.Node({1: rn.Intent(model="bad/1", predict=lambda v: (v, -1))})
    assert [e["event"] for e in n.feed(first)] == ["measurement", "invalid"]
    def cancel(v):
        n.revoke(1)
        return v, 0
    n = rn.Node({1: rn.Intent(model="cancel", predict=cancel)})
    assert [e["event"] for e in n.feed(first)] == ["measurement"] and not n.pending
    reject(lambda: rn.Node({3: rn.Intent(model="bad", predict=lambda v: (v, 0))}))


def run(assist, root, num):
    n = rn.lab(assist)
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    archive, events = root/f"{num}.rn1", root/f"{num}.jsonl"
    timing = []
    with archive.open("xb") as a, events.open("xb") as out, subprocess.Popen(
            [str(Path(sys.argv[1]).resolve())], stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, stdin=subprocess.DEVNULL) as p:
        writer = rn.Recorder(a)
        for raw in p.stdout:
            start = time.perf_counter_ns()
            items = n.feed(raw)
            writer.append(raw)
            for item in items:
                out.write(rn.encode(item))
            timing.append(time.perf_counter_ns()-start)
        writer.finish()
        for item in n.close():
            out.write(rn.encode(item))
        diag = p.stderr.read()
        assert p.wait(timeout=5) == 0
    elapsed = time.perf_counter_ns()-wall
    used = time.process_time_ns()-cpu
    rss = peak()
    source_cpu, source_peak = diag.split()
    data = archive.read_bytes()
    pipe = b"".join(data.splitlines(True)[1:-1])
    hist = list(rn.history(data.splitlines(True)))
    assert len(hist) == 96 and all(e["event"] == "history" for e in hist)
    rows = [json.loads(line) for line in events.read_bytes().splitlines()]
    def group(event):
        return [e for e in rows if e["event"] == event]
    ordinary = [e for e in rows if e["event"] in ("measurement","late","notify")]
    obs = [e for e in ordinary if e["event"] != "notify"]
    assert len(obs) == 96 and len(group("measurement")) == 90
    assert [e["capture"] for e in group("late")] == [200000000]*3+[400000000]*3
    assert all(all(o[k] == h[k] for k in h if k != "event") for o,h in zip(obs,hist))
    assert [(e["kind"],e["seq"]) for e in group("notify") if e["kind"] == 1] == [(1,1),(1,31)]
    assert all(e["kind"] == 1 for e in group("hint"))
    corr = group("correction")
    assert len(corr) == (55 if assist else 0)
    assert [e["reason"] for e in group("invalid")] == (["expiry"]*2+["disconnect"] if assist else [])
    if assist:
        assert len(group("hint")) == 58
        assert max(e["error"] for e in corr) == 2010
        assert all(e["actual_seq"] == e["seq"]+1 and e["at"] < e["expiry"] for e in corr)
    timing.sort()
    result = dict(assist=assist, archive_sha256=hashlib.sha256(data).hexdigest(),
                  live=len(group("measurement")), late=len(group("late")), notify=len(group("notify")),
                  corrected=len(corr), within_radius=sum(abs(e["error"])<=e["radius"] for e in corr),
                  mae_mC=sum(abs(e["error"]) for e in corr)/len(corr) if corr else None,
                  pipe_B=len(pipe), archive_B=len(data), events_B=events.stat().st_size,
                  total_B=len(pipe)+len(data)+events.stat().st_size, diagnostic_B=len(diag),
                  elapsed_ns=elapsed, reader_cpu_ns=used, producer_cpu_s=float(source_cpu),
                  reader_cumulative_peak_B=rss, producer_peak_B=int(source_peak),
                  process_ns=[timing[(len(timing)*q+99)//100-1] for q in (50,95,99)])
    return result, (data,ordinary)


def cli(root, archive):
    expected = b"".join(archive.splitlines(True)[1:-1])
    cmd = [sys.executable, "-I", "-B", str(Path(rn.__file__).resolve())]
    path = root/"archive with spaces.rn1"
    def invoke(*flags, data=expected, success=True):
        result = subprocess.run(cmd+list(flags), input=data, capture_output=True, timeout=15)
        assert (result.returncode == 0) == success, result.stderr
        return [json.loads(line) for line in result.stdout.splitlines()]
    ordinary = invoke("--record", str(path))
    assert all(e["event"] in ("measurement", "late", "notify") for e in ordinary)
    assert path.read_bytes() == archive
    invoke("--record", str(path), success=False)
    assert path.read_bytes() == archive
    invoke(data=archive, success=False)
    invoke("--history", data=expected, success=False)
    invoke("--history", data=archive[:-1], success=False)
    invoke("--history", data=archive.replace(b"20000\n", b"21000\n", 1), success=False)
    invoke("--history", data=rn.MAGIC+expected+expected, success=False)
    history = invoke("--history", data=path.read_bytes())
    assert len(history) == 96 and all(e["event"] == "history" for e in history)
    assert invoke("--assist")[-1]["reason"] == "disconnect"
    bad = expected.splitlines(True)[0]+b"RN2 lab 1 2 10000000 11000000 21000\n"
    assert invoke("--assist", data=bad, success=False)[-1]["reason"] == "fault"


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    edges()
    results = []
    with tempfile.TemporaryDirectory(dir="build/rn1") as tmp:
        for j, enabled in enumerate([False,True,True,False]):
            row, pair = run(enabled, Path(tmp), j)
            if j == 0:
                baseline = pair
            assert pair == baseline
            results.append(row)
        cli(Path(tmp), baseline[0])
    print(json.dumps(dict(platform=sys.platform,runs=results)))
