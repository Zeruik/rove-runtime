# SPDX-License-Identifier: MIT
"""Offline black-box MCP client and deterministic in-flight cancellation probe."""
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import threading

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from tools import observation_mcp as m
from tools.rove_node import history

CMD = [sys.executable, "-I", "-B", "-S", str(BASE/"tools/observation_mcp.py")]
INIT = dict(protocolVersion="2025-11-25", capabilities={}, clientInfo=dict(name="lab", version="1"))


def rpc(method, rid=None, **params):
    value = dict(jsonrpc="2.0", method=method, params=params)
    if rid is not None:
        value["id"] = rid
    return (json.dumps(value)+"\n").encode()


def call(rid, name="rove_observations", **args):
    return rpc("tools/call", rid, name=name, arguments=args)


def client(alias):
    file = m.ROOT/(alias+".rn1")
    raw = file.read_bytes()
    rows = list(history(raw.splitlines(keepends=True)))
    sha = hashlib.sha256(raw).hexdigest()
    p = sp.Popen(CMD+[alias], stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.PIPE, cwd=BASE)
    guard = threading.Timer(12, p.kill)
    guard.start()

    def send(line):
        p.stdin.write(line)
        p.stdin.flush()

    def ask(line):
        send(line)
        res = json.loads(p.stdout.readline())
        assert res["jsonrpc"] == "2.0" and res["id"] == json.loads(line)["id"]
        return res

    def ok(request):
        result = ask(request)["result"]
        assert not result["isError"]
        data = result["structuredContent"]
        assert json.loads(result["content"][0]["text"]) == data
        assert data["archive"] == alias and data["fileSha256"] == sha
        assert data["status"] == "history" and data["clock"] == "sim_ns"
        assert all(data[x] == "unknown" for x in
                   ("readerExpiry", "readerGaps", "historicalRecovery", "callbackOutcome"))
        return data

    try:
        assert ask(rpc("tools/list", 0))["error"]["code"] == -32002
        init = ask(rpc("initialize", 1, **INIT))["result"]
        assert init["protocolVersion"] == INIT["protocolVersion"] and init["capabilities"] == {"tools": {}}
        assert ask(rpc("tools/list", 2))["error"]["code"] == -32002
        send(rpc("notifications/initialized"))
        tools = ask(rpc("tools/list", "catalog"))["result"]["tools"]
        assert [t["name"] for t in tools] == ["rove_coverage", "rove_observations"]
        assert all(t["annotations"]["readOnlyHint"] for t in tools)
        assert ask(rpc("resources/list", 3))["error"]["code"] == -32601
        assert ask(call(4, "unsupported"))["error"]["code"] == -32602
        for i, args in enumerate([{}, {"kind": "batch"}, {"kind": "temperature", "limit": True},
                                  {"kind": "humidity", "path": "other.rn1"},
                                  {"kind": "humidity", "limit": 17},
                                  {"kind": "temperature", "fromNs": 4, "untilNs": 4},
                                  {"kind": "humidity", "archive": "h5"}]):
            assert ask(call(i+5, **args))["result"]["isError"]
        verified = {}
        n = 20
        for k, kind in enumerate(("temperature", "humidity"), 1):
            ref = [r for r in rows if r["kind"] == k]
            summary = ok(call(n, "rove_coverage", kind=kind))
            n += 1
            assert summary["recorded"] == summary["expected"] == len(ref)
            assert summary["missingSequences"] == []
            late = [r["seq"] for r in ref if r["visible"] - r["capture"] >= 8000000]
            assert summary["expiredSequences"] == late
            page = ok(call(n, kind=kind, expiredOnly=True))
            assert [r["seq"] for r in page["rows"]] == late
            n += 1
            got, after = [], 0
            while after is not None:
                page = ok(call(n, kind=kind, afterSeq=after, limit=7))
                n += 1
                assert len(page["rows"]) <= 7
                got.extend(page["rows"])
                after = page["nextAfterSeq"]
                assert len(got) <= len(ref)
            expected = [dict(seq=r["seq"], value=r["value"], captureNs=r["capture"],
                             visibleNs=r["visible"], ageNs=r["visible"]-r["capture"],
                             expiredAtVisibility=r["seq"] in late) for r in ref]
            assert got == expected and page["unit"] == ref[0]["unit"]
            window = ok(call(n, kind=kind, fromNs=20000000, untilNs=40000000))
            n += 1
            assert window["rows"] == [r for r in expected if 20000000 <= r["captureNs"] < 40000000]
            verified[kind] = dict(count=len(ref), expired=late)
        send(rpc("notifications/cancelled", requestId=n-1))
        assert ask(rpc("ping", n))["result"] == {}
        send(b"{\n")
        assert json.loads(p.stdout.readline())["error"]["code"] == -32700
        p.stdin.close()
        assert p.wait(timeout=4) == 0 and not p.stdout.read() and not p.stderr.read()
        assert file.read_bytes() == raw
        return dict(alias=alias, sha256=sha, archive_rows=len(rows), results=verified)
    finally:
        guard.cancel()
        if p.poll() is None:
            p.kill()
            p.wait()


def cancellation():
    # Hold the query after dispatch. No sleeps or timing assumption.
    enter, resume = threading.Event(), threading.Event()
    original = m.query
    def delayed(*args):
        enter.set()
        assert resume.wait(3)
        return original(*args)
    out = []
    server = m.Server(m.snapshot("room"), out.append)
    server.accept(rpc("initialize", 1, **INIT))
    server.accept(rpc("notifications/initialized"))
    m.query = delayed
    thread = threading.Thread(target=server.work)
    thread.start()
    try:
        server.accept(call(2, kind="temperature"))
        assert enter.wait(3)
        server.accept(call(3, kind="humidity"))
        for rid in (2, 3):
            server.accept(rpc("notifications/cancelled", requestId=rid))
        server.accept(call(4, kind="temperature"))
    finally:
        resume.set()
        server.jobs.put(None)
        thread.join(4)
        m.query = original
    assert not thread.is_alive() and not server.pending
    assert [r["id"] for r in out] == [1, 4] and out[-1]["result"]["isError"] is False


def broken_output():
    # Fill all four queue slots while the first response is held by the writer.
    import io
    blocked, release = threading.Event(), threading.Event()
    def send(message):
        if message["id"] == 2:
            blocked.set()
            assert release.wait(3)
            raise BrokenPipeError()
    instance = m.Server(m.snapshot("room"), send)
    instance.accept(rpc("initialize", 1, **INIT))
    instance.accept(rpc("notifications/initialized"))
    instance.accept(call(2, kind="temperature"))
    class Source(io.BytesIO):
        def readline(self, limit):
            assert blocked.wait(3)
            for i in range(3, 7):
                instance.accept(call(i, kind="humidity"))
            assert instance.jobs.full()
            release.set()
            return b""
    try:
        instance.run(Source())
    except OSError:
        assert instance.failed.is_set() and not instance.pending
        return
    raise AssertionError("broken pipe hidden")


def boundaries():
    for alias in ("room.rn1", "../room", "other"):
        p = sp.run(CMD+[alias], input=b"", capture_output=True, timeout=5)
        assert p.returncode and not p.stdout and alias.encode() not in p.stderr
    old = m.ROOT
    try:
        with tempfile.TemporaryDirectory(dir=BASE/"build") as folder:
            m.ROOT = Path(folder)
            raw = (old/"room.rn1").read_bytes()
            for bad in (raw[:-1], raw+b"x", (old/"h5.rn1").read_bytes()):
                (m.ROOT/"room.rn1").write_bytes(bad)
                try:
                    m.snapshot("room")
                except ValueError:
                    continue
                raise AssertionError("accepted unverified data")
    finally:
        m.ROOT = old


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    runs = [client(alias) for alias in ("room", "h5")]
    cancellation()
    broken_output()
    boundaries()
    print(json.dumps(dict(platform=sys.platform, protocol=m.VERSION, snapshots=runs,
                          cancellation=["inflight", "queued", "late"], unchanged=True, broken_pipe="drained")))
