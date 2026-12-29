# SPDX-License-Identifier: MIT
"""Experimental stdio MCP subset. One pinned synthetic RN1 snapshot per process."""
import hashlib
import json
from pathlib import Path
import queue
import stat
import sys
import threading

if __package__:
    from . import rove_node as rn
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rove_node as rn

VERSION = "2025-11-25"
ROOT = Path(__file__).resolve().parents[1] / "build" / "observation-input"
PINS = {
    "room": ("820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f", (6, 3, 0)),
    "h5": ("7755db32d1def6652a30135567dabb3f41fe15e0736b974d67468d93641f570a", (60, 30, 6)),
}
KINDS = {"temperature": 1, "humidity": 2}
AGE = rn.Intent().age
MAX = 2**53 - 1


def require(test):
    if not test:
        raise ValueError("invalid")


def snapshot(alias):
    require(alias in PINS)
    digest, expected = PINS[alias]
    path = ROOT / (alias + ".rn1")
    for entry in (ROOT.parent, ROOT, path):
        info = entry.lstat()
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 1024)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 262144)
    with path.open("rb") as src:
        raw = src.read(262145)
    require(hashlib.sha256(raw).hexdigest() == digest)
    rows = tuple(rn.history(iter(raw.splitlines(keepends=True))))
    require(tuple(sum(r["kind"] == k for r in rows) for k in (1, 2, 3)) == expected)
    return alias, rows


FILTER = dict(kind=dict(type="string", enum=list(KINDS)))
PAGE = dict(FILTER, fromNs=dict(type="integer", minimum=0, maximum=MAX),
            untilNs=dict(type="integer", minimum=1, maximum=MAX),
            afterSeq=dict(type="integer", minimum=0, maximum=MAX),
            limit=dict(type="integer", minimum=1, maximum=16),
            expiredOnly=dict(type="boolean"))
TOOLS = {"rove_coverage": (FILTER, "Full archive counts and source visibility age. Reader outcomes unknown."),
         "rove_observations": (PAGE, "List history by capture time [fromNs, untilNs). Resume after a sequence.")}
CATALOG = [dict(name=name, description=desc,
                annotations=dict(readOnlyHint=True, destructiveHint=False, openWorldHint=False),
                inputSchema=dict(type="object", properties=props, required=["kind"],
                                 additionalProperties=False))
           for name, (props, desc) in TOOLS.items()]


def query(data, name, args, cancelled):
    alias, rows = data
    props = TOOLS[name][0]
    require(set(args) <= set(props) and type(args.get("kind")) is str and args["kind"] in KINDS)
    for key, value in args.items():
        spec = props[key]
        if spec["type"] == "integer":
            require(type(value) is int and spec["minimum"] <= value <= spec["maximum"])
        elif spec["type"] == "boolean":
            require(type(value) is bool)
    lo, hi = args.get("fromNs", 0), args.get("untilNs", MAX)
    require(lo < hi)
    kind = KINDS[args["kind"]]
    digest, counts = PINS[alias]
    result = dict(archive=alias, fileSha256=digest, schema="RN1", clock="sim_ns",
                  kind=args["kind"], unit=rn.FIELDS[kind][0], status="history",
                  expiryAtVisibilityNs=AGE, readerGaps="unknown", readerExpiry="unknown",
                  historicalRecovery="unknown", callbackOutcome="unknown")
    selected, expired = [], []
    for r in rows:
        if cancelled.is_set():
            return None
        if r["kind"] != kind:
            continue
        age = r["visible"] - r["capture"]
        late = age >= AGE
        if late:
            expired.append(r["seq"])
        if (lo <= r["capture"] < hi and r["seq"] > args.get("afterSeq", 0)
                and (late or not args.get("expiredOnly", False))):
            selected.append(dict(seq=r["seq"], captureNs=r["capture"], visibleNs=r["visible"],
                                 value=r["value"], ageNs=age, expiredAtVisibility=late))
    if name == "rove_coverage":
        present = {row["seq"] for row in selected}
        result.update(expected=counts[kind-1], recorded=len(selected), expiredSequences=expired,
                      missingSequences=sorted(set(range(1, counts[kind-1]+1))-present))
    else:
        limit = args.get("limit", 16)
        result.update(rows=selected[:limit],
                      nextAfterSeq=selected[limit-1]["seq"] if len(selected) > limit else None)
    return result


def identifier(value):
    return (type(value) is int and abs(value) <= MAX or
            type(value) is str and len(value) <= 128)


def unique(pairs):
    require(len(dict(pairs)) == len(pairs))
    return dict(pairs)


class Server:
    def __init__(self, data, send):
        self.data, self._send = data, send
        self.output = threading.Lock()
        self.failed = threading.Event()
        self.state = "new"
        self.lock = threading.Lock()
        self.jobs = queue.Queue(4)
        self.pending = {}

    def send(self, message, token=None):
        with self.output:
            # A cancellation before this point suppresses the reply. Once
            # committed, a synchronous pipe write cannot be retracted.
            if self.failed.is_set() or (token is not None and token.is_set()):
                return
            try:
                self._send(message)
            except OSError:
                self.failed.set()

    def reply(self, rid, result):
        self.send(dict(jsonrpc="2.0", id=rid, result=result))

    def error(self, rid, code, message):
        self.send(dict(jsonrpc="2.0", id=rid, error=dict(code=code, message=message)))

    def accept(self, line):
        try:
            m = json.loads(line.decode("utf8"), object_pairs_hook=unique,
                           parse_constant=lambda _: require(False))
        except (ValueError, RecursionError):
            return self.error(None, -32700, "Parse error")
        if (type(m) is not dict or m.get("jsonrpc") != "2.0" or type(m.get("method")) is not str
                or ("id" in m and not identifier(m["id"]))):
            return self.error(None, -32600, "Invalid Request")
        method, p = m["method"], m.get("params", {})
        if "id" not in m:
            if type(p) is dict:
                if method == "notifications/initialized" and self.state == "negotiated":
                    self.state = "ready"
                if method == "notifications/cancelled" and identifier(p.get("requestId")):
                    with self.lock:
                        token = self.pending.get(p["requestId"])
                        if token is not None:
                            token.set()
            return
        rid = m["id"]
        with self.lock:
            duplicate = rid in self.pending
        if duplicate:
            return self.error(None, -32600, "Duplicate active id")
        try:
            require(type(p) is dict and set(m) <= {"jsonrpc", "id", "method", "params"})
            p.pop("_meta", None)
            if method == "ping":
                return self.reply(rid, {})
            if method == "initialize":
                info = p.get("clientInfo")
                require(self.state == "new" and type(p.get("protocolVersion")) is str
                        and type(p.get("capabilities")) is dict and type(info) is dict
                        and all(type(info.get(k)) is str for k in ("name", "version")))
                self.state = "negotiated"
                return self.reply(rid, dict(protocolVersion=VERSION, capabilities={"tools": {}},
                                             serverInfo=dict(name="rove-history-lab", version="0.1.0-dev")))
            if self.state != "ready":
                return self.error(rid, -32002, "Initialize first")
            if method == "tools/list":
                require(not p)
                return self.reply(rid, dict(tools=CATALOG))
            if method != "tools/call":
                return self.error(rid, -32601, "Method not found")
            name, args = p.get("name"), p.get("arguments", {})
            require(set(p) <= {"name", "arguments"} and type(name) is str and name in TOOLS
                    and type(args) is dict)
        except ValueError:
            return self.error(rid, -32602, "Invalid params")
        token = threading.Event()
        with self.lock:
            try:
                self.pending[rid] = token
                self.jobs.put_nowait((rid, name, args, token))
                return
            except queue.Full:
                del self.pending[rid]
        self.error(rid, -32000, "Queue full")

    def work(self):
        while (item := self.jobs.get()) is not None:
            rid, name, args, token = item
            try:
                result = query(self.data, name, args, token)
                payload = dict(content=[dict(type="text", text=json.dumps(result))],
                               structuredContent=result, isError=False)
            except ValueError:
                payload = dict(content=[dict(type="text", text="Check kind, allowed fields, range and limit.")],
                               isError=True)
            self.send(dict(jsonrpc="2.0", id=rid, result=payload), token)
            with self.lock:
                del self.pending[rid]

    def run(self, source):
        worker = threading.Thread(target=self.work)
        worker.start()
        try:
            while not self.failed.is_set() and (line := source.readline(16385)):
                if len(line) > 16384 or not line.endswith(b"\n"):
                    self.error(None, -32700, "Invalid frame")
                    break
                self.accept(line)
        finally:
            while worker.is_alive():
                try:
                    self.jobs.put(None, timeout=.1)
                    break
                except queue.Full:
                    continue
            worker.join()
            if self.failed.is_set() or self.pending:
                raise OSError("stdio unavailable")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in PINS:
        sys.exit("Select one fixture: room or h5")
    try:
        data = snapshot(sys.argv[1])
    except (OSError, ValueError):
        sys.exit("Synthetic archive unavailable or not verified")
    def send(message):
        sys.stdout.buffer.write(rn.encode(message))
        sys.stdout.buffer.flush()

    try:
        Server(data, send).run(sys.stdin.buffer)
    except OSError:
        sys.exit("stdio unavailable")
