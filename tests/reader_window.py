# SPDX-License-Identifier: MIT
"""Standalone synthetic handoff tests. No external reader, package or network required."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import reader_window_reference as ref
from tools import reader_window as adapter, rn1_epoch as epoch, rove_node as rn

PATH = ROOT / "examples/reader-window.json"
REQUEST = dict(scope=("paper", "box", "review", "light"), clock=("paper-us", "us", 6),
               origin=(9, 2, 1), at_ns=14000000,
               pin="105234fee9ba8fe6984c3799c028b37b19950b3ffdb790f683bcdafa16d3c0ca")
FLAGS = ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
         "-Iinclude", "-Isrc/experimental"]


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(blob):
    return sha256(blob).hexdigest()


@contextmanager
def compiler():
    path = ROOT / "build"
    path.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="window references ", dir=path) as place:
        exe = Path(place) / ("check.exe" if sys.platform == "win32" else "check")
        p = subprocess.run(["g++", *FLAGS, "tests/reader_window_native.cpp", "-o", exe],
                           cwd=ROOT, capture_output=True, timeout=120)
        need(p.returncode == 0 and not p.stderr, "C++17 build")
        yield exe


def check_cli(data, req, expected, answer):
    argv = [sys.executable, "-I", "-B", "-S", "tools/reader_window.py", "--scope", *req["scope"],
            "--clock", *map(str, req["clock"]), "--local", *map(str, req["origin"])]
    for option, key in (("--at-ns", "at_ns"), ("--sha256", "pin")):
        if req[key] is not None:
            argv.extend((option, str(req[key])))
    p = subprocess.run(argv, cwd=ROOT, input=data or b"", capture_output=True, timeout=15)
    code = {"history": 0, "empty": 0, "rejected": 2, "unknown": 3}[expected]
    need(p.returncode == code and not p.stderr and p.stdout == ref.encoded(answer), "CLI mismatch")
    return dict(exit=code, stdout_B=len(p.stdout), stdout_sha256=digest(p.stdout))


def check_native(exe, req, records, expected):
    # The C++ implementation receives the original integer keys and times.
    message = " ".join(map(str, (*req["origin"], req["at_ns"], len(records)))) + "\n"
    message += "".join(f"{r['capture_ms']*1000000} {r['seq']}\n" for r in records)
    p = subprocess.run([exe], input=message.encode(), capture_output=True, timeout=10)
    prefix = ("RNE1 %d %d %d " % req["origin"]).encode()
    body = expected.splitlines(True)[1:-1]
    need(p.returncode == 0 and not p.stderr and p.stdout == b"".join(prefix+x for x in body),
         "native framing or ID drift")
    return len(p.stdout)


def check(data, req, expected, *, exe=None, cli=False):
    ordinary, original, ages, archive, seal = ref.compare(data, **req)
    handoff = adapter.receive(data, **req)
    report, index = handoff
    need(ordinary == report["state"] == expected, (ordinary, report["state"], expected))
    need(report["schema"] == "rove.reader-references/1" and report["current"] is False
         and report["downstream_delivery_ns"] is None and report["retry"] is False,
         "downstream claim")
    summary = dict(state=expected, reason=report["reason"], window_B=len(data or b""))
    if cli:
        summary["cli"] = check_cli(data, req, expected, report)
    if expected in ("history", "empty"):
        selected = report["selection"]
        window = json.loads(data)
        need(selected["window_sha256"] == req["pin"] and
             all(selected[k] == window[k] for k in ("at_ns", "clock", "start_ms", "end_ms",
                                                     "source", "group", "session", "reader", "unit")),
             "selection drift")
    if expected != "history":
        need(index is None and "local_origin" not in report and "seal_sha256" not in report,
             "false recording")
        if expected == "empty":
            need(report["rows"] == [] and report["row_clock_verified"] is False, "empty identity")
        else:
            need("rows" not in report and "selection" not in report, "partial result")
        return summary
    need(report["row_clock_verified"] is True and report["local_origin"] == list(req["origin"]),
         "unverified row scope")
    need(index.archive == archive and index.seal == seal and
         report["seal_sha256"] == index.pin == digest(seal), "different history")
    need(ref.encoded([r["observation"] for r in report["rows"]]) == ref.encoded(original),
         "source projection changed")
    need([r["reference_age"] for r in report["rows"]] == ages, "age mismatch")
    history = list(rn.history(archive.splitlines(True)))
    for i, (item, record, row) in enumerate(zip(report["rows"], history, original, strict=True), 1):
        need(record["event"] == "history" and record["unit"] == "batch" and
             item["rn1_seq"] == record["seq"] == i and record["value"] == row["seq"] and
             record["capture"] == 1000000*row["capture_ms"] and record["visible"] == req["at_ns"],
             "reference mismatch")
    args = (req["origin"], index.pin, archive, seal)
    cut = req["at_ns"]
    then = epoch.review(*args, cut)
    need(then.state == "history" and then.reason == ages[-1], "last reference")
    if cut:
        need(epoch.review(*args, cut-1).reason == "not_visible", "reference backdated")
    need(epoch.review(*args, cut+1).reason == "outside_recording", "reference projected forward")
    summary.update(sequences=[r["seq"] for r in original], ages=ages, archive_B=len(archive),
                   seal_B=len(seal), archive_sha256=digest(archive), seal_sha256=digest(seal))
    if exe:
        summary["native_frame_B"] = check_native(exe, req, original, archive)
    return summary


def controls(exe):
    raw = PATH.read_bytes()
    need(digest(raw) == REQUEST["pin"], "fixture")
    tests = {}
    data = json.loads(raw)
    try:
        rn.Node({3: rn.Intent()}).feed(raw)
    except ValueError as exc:
        tests["direct_rn1"] = str(exc)
    else:
        raise ValueError("ordinary RN1 should not accept JSON")
    r = epoch.Reader()
    need(r.open(REQUEST["origin"], 2).state == "opened", "reader open")
    direct = r.feed(raw)
    need(direct.state == "rejected" and direct.reason == "frame", "raw RNE1")
    tests["direct_rne1"] = [direct.state, direct.reason]
    base = tests["ordinary_vs_adapter"] = check(raw, REQUEST, "history", exe=exe, cli=True)
    need(base["ages"] == ["expired_then", "eligible_then"] and base["sequences"] == [1, 4],
         "frozen schedule")
    tests["no_window"] = check(b"", REQUEST, "unknown", cli=True)
    for key in ("at_ns", "pin"):
        tests["missing_"+key] = check(raw, {**REQUEST, key: None}, "unknown", cli=True)
    for name, patch in [
        ("old_digest", dict(pin="0"*64)), ("other_cut", dict(at_ns=14000001)),
        ("reader", dict(scope=("paper", "box", "other", "light"))),
        ("other_group", dict(scope=("other", "box", "review", "light"))),
        ("source", dict(scope=("paper", "box", "review", "mass"))),
        ("session", dict(scope=("paper", "other", "review", "light"))),
        ("epoch", dict(clock=("paper-us", "us", 7))), ("old_clock", dict(clock=("old", "us", 6))),
        ("ticks", dict(clock=("paper-us", "ns", 6))), ("local", dict(origin=(9, 2, 0)))]:
        tests[name] = check(raw, {**REQUEST, **patch}, "rejected", cli=True)

    def probe(name, candidate, state="rejected", native=False, cli=False):
        blob = candidate if type(candidate) is bytes else ref.encoded(candidate)
        req = dict(REQUEST, pin=digest(blob))
        tests[name] = check(blob, req, state, exe=exe if native else None, cli=cli)
        return tests[name]

    probe("empty", dict(data, rows=[]), "empty", cli=True)
    probe("delivery", dict(data, downstream_delivery_ns=14000000))
    probe("wrong_version", dict(data, schema="kinet.reader-window/2"), cli=True)
    probe("inspection", dict(data, schema="kinet.observation-availability/1"), cli=True)
    probe("extra_field", dict(data, explanation="later"))
    probe("wrong_unit", dict(data, unit="g"))
    probe("too_many", dict(data, rows=data["rows"]*33))
    probe("truncated", raw[:-2])
    probe("no_lf", raw[:-1])
    probe("duplicate_key", b'{"clock":"sim-ns",'+raw[1:])
    probe("wrong_type", b"true\n")
    probe("too_large", b"["*65537)
    probe("reversed", dict(data, rows=data["rows"][::-1]))
    for name, patch in [
        ("mixed_epoch", dict(epoch=7)), ("duplicate_seq", dict(seq=1)),
        ("equal_capture", dict(capture_ms=6)), ("before_capture", dict(visible_ms=7)),
        ("wrong_number", dict(seq=True)), ("float", dict(value=321.0)),
        ("low", dict(value=-1)), ("interval", dict(ready_ns=[14000001, 14000000])),
        ("regress", dict(processed_ns=[9999997, 10999998])),
        ("upper_regress", dict(processed_ns=[9999998, 9999999])),
        ("missing_stage", dict(ready_ns=None)), ("conflict", dict(receipt_confirmed_ns=13999999)),
        ("knowledge", dict(evidence_known_ns=13999999)),
        ("mapping_one_ns_late", dict(mapping_known_ns=14000001, evidence_known_ns=14000001)),
        ("confirmation_one_ns_late", dict(receipt_confirmed_ns=14000001, evidence_known_ns=14000001)),
        ("ready_one_ns_late", dict(ready_ns=[13999999, 14000001])),
        ("extra_future", dict(mapping_withdrawn_ns=14000001))]:
        obj = deepcopy(data)
        obj["rows"][1].update(patch)
        probe(name, obj, cli=(name in ("mapping_one_ns_late", "equal_capture")))
    obj = deepcopy(data)
    del obj["rows"][1]["mapping_known_ns"]
    probe("missing_field", obj)
    obj = deepcopy(data)
    obj["rows"][1]["value"] += 1
    changed = probe("different_scalar", obj, "history", native=True, cli=True)
    need(base["seal_sha256"] == changed["seal_sha256"] and
         base["cli"]["stdout_sha256"] != changed["cli"]["stdout_sha256"], "index ambiguity lost")
    need(check(ref.encoded(obj), REQUEST, "rejected")["reason"] == "window_digest", "wrong value")
    need(PATH.read_bytes() == raw, "input changed")
    return tests


if __name__ == "__main__":
    with compiler() as exe:
        results = controls(exe)
    files = ("examples/reader-window.json", "tools/reader_window.py", "tools/rn1_epoch.py",
             "tools/rove_node.py", "src/experimental/rove/rn1_epoch.hpp",
             "src/experimental/rove/rn1_order.hpp", "tests/reader_window.py",
             "tests/reader_window_native.cpp", "tests/reader_window_reference.py")
    print(json.dumps(dict(os=platform.system(), arch=platform.machine(), python=platform.python_version(),
                          compiler=subprocess.check_output(["g++", "-dumpfullversion"], text=True).strip(),
                          flags=FLAGS, sources={n: digest((ROOT/n).read_bytes()) for n in files}, tests=results),
                     indent=2))
