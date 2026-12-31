# SPDX-License-Identifier: MIT
"""Frozen authority trace, two ordinary encodings and application byte accounting."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from record_window_cases import cases, digest, ordinary, ref
from tools import record_window as record

# One verified token per exact projection. No token is made from incoming bytes.
TOKENS = {
    "a": "RQB1:item-a:sim-ms:14:105234fee9ba8fe6984c3799c028b37b19950b3ffdb790f683bcdafa16d3c0ca",
    "b": "RQB1:item-b:sim-ms:15:69323a3df9f205c0da4a2d746e05e661d9303d90645757a0b8b4805551e2dc44",
    "c": "RQB1:item-c:sim-ms:15:4fdba9013516dd8a8f5285d86f3296fdf9cf1a94f3517c5a60533cd75a5db1e8",
    "d": "RQB1:item-d:sim-ms:15:ca29aeea8702c1c5ff0173078046d5fe47977270e15c6f4b5201ea6fc6e102e2",
}
HELD = {
    "a": "5898a233fbbd8efdb631fce9ab1fb8652aa3a4279183ede088f8d68210c96e9a",
    "b": "02bc38b0bd512a4b51dd0a064a73ad34a8fe8a8d729f8a463755fd327847303d",
    "c": "46b460a453e852908424e4aac58477cf6abe43d0b5f70b6edb13fec35e225dbc",
    "d": "b2ce91d7a31a3644f7d0ba7a3ef55b78d56dcb3dd12b0a50bf2606037b9f5555",
}
encode = ref.encoded
require = ref.require


def fixtures():
    inputs = cases()
    windows = dict(a=inputs["lesson"][0], b=inputs["equal"][0], c=inputs["empty_equal"][0])
    new = json.loads(windows["b"])
    new["session"] = "box-next"
    for row in new["rows"]:
        row["epoch"] = 7
    windows["d"] = encode(new)
    for k, raw in windows.items():
        require(digest(raw) == TOKENS[k].split(":")[-1] and digest(TOKENS[k].encode()) == HELD[k])
    return windows


def profile(item):
    source = ("paper", "box-next" if item == "d" else "box", "review", "light")
    clock = ("paper-us", "us", 7 if item == "d" else 6)
    return (source, clock, 14000000 if item == "a" else 15000000, "item-"+item, HELD[item])


class Step(NamedTuple):
    op: str
    key: tuple
    now: int
    expected: str
    fields: tuple = ()
    token: str | None = None  # ordinary client only on read, never sent on cache reads
    until: int = 0
    data: bytes = b""
    origin: tuple = ()
    lookup: str = ""


def traces():
    windows = fixtures()

    def read(key, now, item, *, expect=None, mode="hit", raw=None, fields=None):
        live = mode == "hit"
        state = expect or (("empty" if item == "c" else "history") if live else "unknown")
        return Step("read", key, now, state, fields or profile(item), TOKENS[item] if live else None,
                    data=windows[item] if raw is None else raw, origin=(32, 8, now), lookup=mode)

    def bind(key, now, item, until=1000, state="bound", token=None):
        return Step("bind", key, now, state, profile(item), token or TOKENS[item], until)

    def drop(key, now, state="revoked"):
        return Step("revoke", key, now, state)

    runs = {}
    for rounds, churn in [(1, False), (2, False), (4, False), (8, False), (4, True)]:
        series = []
        for generation in range(1, (rounds if churn else 1)+1):
            keys = [((41, slot, generation), item) for slot, item in enumerate("abc", 1)]
            for key, item in keys:
                series.append(bind(key, len(series)+1, item))
            for _ in range(1 if churn else rounds):
                for key, item in keys:
                    series.append(read(key, len(series)+1, item))
            for key, _ in keys:
                series.append(drop(key, len(series)+1))
        runs["churn4" if churn else f"rounds{rounds}"] = series

    one, two, three, missing = (41, 1, 1), (41, 1, 2), (41, 1, 3), (41, 2, 1)
    scope, clock, cut, name, pin = profile("a")
    # Explicit source-side facts. The full sender withholds unavailable tokens.
    # No decisions here depend on seeing what the cache later does.
    runs["interruptions"] = [
        read(one, 1, "a", mode="unbound"),
        bind(one, 2, "a", 13),
        read(one, 3, "a"),
        bind(two, 4, "b", state="occupied"),
        read(two, 5, "b", mode="generation"),
        read(one, 6, "a", fields=(scope, clock, cut, name, None), mode="missing"),
        read(one, 7, "a", fields=(scope, clock, cut, name, "0"*64), expect="rejected"),
        read(one, 8, "a", fields=(scope, clock, cut, "item-b", pin), expect="rejected"),
        read(one, 9, "a", raw=windows["a"].replace(b'"value":318', b'"value":319'), expect="rejected"),
        read(one, 10, "b", mode="scope"),
        read(one, 11, "a", fields=(scope, ("paper-us", "us", 7), cut, name, pin), mode="scope"),
        read(one, 12, "a"),
        read(one, 13, "a", mode="expired"),
        bind(one, 14, "a", state="generation"),
        bind(two, 15, "c"),
        read(two, 16, "c"),
        drop(two, 17),
        read(two, 18, "c", mode="revoked"),
        bind(two, 19, "c", state="generation"),
        bind(three, 20, "d"),
        drop(two, 21, "generation"),
        read(two, 22, "c", mode="generation"),
        read(three, 23, "b", mode="scope"),
        read(three, 24, "d"),
        bind(missing, 25, "a", state="binding_digest", token=TOKENS["a"].replace(":14:", ":16:")),
        read(missing, 26, "a", mode="unbound"),
        read((40, 1, 3), 27, "d", mode="session"),
        read(three, 28, "d"),
        drop(three, 29),
    ]
    return runs


def split_frame(blob):
    head, sep, rest = blob.partition(b"\n")
    items = json.loads(head)
    require(sep and encode(items) == head+sep)
    return items, rest


def selection(fields):
    scope, clock, cut, name, pin = fields
    return dict(scope=tuple(scope), clock=tuple(clock), at_ns=cut, record_id=name, binding_pin=pin)


def pack(token, mode):
    require(mode in ("F", "P"))
    if token is None:
        return b""
    if mode == "F":
        return token.encode("ascii")
    name, ms, pin = record.BINDING.fullmatch(token).groups()
    return bytes([len(name)]) + name.encode("ascii") + int(ms).to_bytes(8, "big") + bytes.fromhex(pin)


def unpack(raw, mode):
    if not raw:
        return None
    if mode == "F":
        return raw.decode("ascii")
    end = 1+raw[0]
    require(mode == "P" and 1 <= raw[0] <= 32 and len(raw) == end+40)
    name = raw[1:end].decode("ascii")
    ms = int.from_bytes(raw[end:end+8], "big")
    return f"RQB1:{name}:sim-ms:{ms}:{raw[-32:].hex()}"


def parts(answer):
    report, index = answer
    return encode(report), index.archive if index else b"", index.seal if index else b""


def reply(answer, diagnosis=None):
    report, archive, seal = parts(answer)
    header = [len(archive), len(seal)]
    if diagnosis is not None:
        header.append(diagnosis)
    return encode(header) + report + archive + seal


class Ledger:
    """Count real serialized application frames. Include every control and reply."""

    def __init__(self):
        self.cost = dict(request=0, response=0, token=0, window=0, report=0, archive=0, seal=0,
                         bind=0, revoke=0, control_reply=0)
        self.transcript = sha256()
        self.results = sha256()

    def record(self, sent, received, *, answer=None, data=b"", metadata=b"", action=None):
        self.transcript.update(sent)
        self.transcript.update(received)
        if action is not None:
            require(action in ("bind", "revoke") and answer is None)
            self.cost[action] += len(sent)
            self.cost["control_reply"] += len(received)
            return
        self.cost["request"] += len(sent)
        self.cost["response"] += len(received)
        self.cost["window"] += len(data)
        self.cost["token"] += len(metadata)
        for field, blob in zip(("report", "archive", "seal"), parts(answer), strict=True):
            self.cost[field] += len(blob)
            self.results.update(blob)

    def summary(self):
        c = self.cost
        return dict(read_request_B=c["request"], read_response_B=c["response"],
                    request_header_B=c["request"]-c["token"]-c["window"],
                    read_token_B=c["token"], window_B=c["window"],
                    response_header_B=c["response"]-c["report"]-c["archive"]-c["seal"],
                    report_B=c["report"], archive_B=c["archive"], seal_B=c["seal"],
                    bind_request_B=c["bind"], revoke_request_B=c["revoke"],
                    control_reply_B=c["control_reply"],
                    total_B=sum(c[k] for k in ("request", "response", "bind", "revoke", "control_reply")),
                    result_sha256=self.results.hexdigest(), frames_sha256=self.transcript.hexdigest())


def reference(step, mode, ledger):
    require(step.op == "read")
    metadata = pack(step.token, mode)
    request = encode([mode, step.fields, step.origin, len(metadata), len(step.data)]) + metadata + step.data
    (tag, fields, origin, size, length), payload = split_frame(request)
    token = unpack(payload[:size], tag)
    raw = payload[size:]
    require(tag == mode and token == step.token and len(raw) == length and raw == step.data)
    kw = dict(selection(fields), origin=tuple(origin), binding=token)
    state, rows, ages, archive, seal = ordinary(raw, **kw)
    answer = record.receive(raw, **kw)
    report, index = answer
    require(state == step.expected == report["state"])
    require(report["current"] is False and report["downstream_delivery_ns"] is None
            and report["retry"] is False)
    require([r["observation"] for r in report.get("rows", [])] == rows)
    require([r["reference_age"] for r in report.get("rows", [])] == ages)
    require((index.archive if index else None) == archive and (index.seal if index else None) == seal)
    ledger.record(request, reply(answer), answer=answer, data=raw, metadata=metadata)
    return answer


def freeze():
    paths = ("docs/BINDING-CACHE-PLAN.md", "tests/binding_cases.py", "tests/record_window_cases.py",
             "tests/reader_window_reference.py", "tools/record_window.py", "tools/reader_window.py",
             "tools/rn1_epoch.py", "tools/rove_node.py", "examples/reader-window.json")
    runs = {}
    for name, series in traces().items():
        full, packed = Ledger(), Ledger()
        events = [s._replace(data=digest(s.data)) for s in series]
        expected = []
        for step in series:
            if step.op != "read":
                continue
            first = reference(step, "F", full)
            second = reference(step, "P", packed)
            require(parts(first) == parts(second))
            expected.append([step.now, first.report["state"], first.report["reason"],
                             digest(b"".join(parts(first)))])
        runs[name] = dict(events=len(series), trace_sha256=digest(encode(events)),
                          read_results=expected, full=full.summary(), packed=packed.summary())
    return dict(sources={p: digest((ROOT/p).read_bytes()) for p in paths}, runs=runs)


if __name__ == "__main__":
    print(json.dumps(freeze(), indent=2))
