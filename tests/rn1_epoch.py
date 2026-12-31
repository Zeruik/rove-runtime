# SPDX-License-Identifier: MIT
"""Offline RN1 epoch comparison and a staged, fresh-process CLI readback."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
from rn1_epoch_before import build, environment, need, run, setup
import rn1_epoch_cases as ref
import rn1_epoch_plain as plain
from tools import observation_entry, rn1_epoch as ep

A, B, C = ref.A, ref.B, ref.C
MS = ref.MS
FILES = (
    "include/rove/runtime.hpp", "include/rove/wire.hpp", "include/rove/local_graph.hpp",
    "src/experimental/rove/rn1_order.hpp", "src/experimental/rove/rn1_epoch.hpp",
    "tools/rove_node.py", "tools/rn1_epoch.py", "examples/rn1_epoch.cpp", "examples/rn1_epoch.py",
)


def status(d):
    if d.state in {"rejected", "unknown", "expired"}:
        need(d.row is None, "unexpected disclosure")
    return d.state, d.reason


def compare(folder):
    lines = run([build(folder, "tests/rn1_epoch.cpp")], folder).splitlines(True)
    emitted = [s.removeprefix(b"emitted row ") for s in lines if s.startswith(b"emitted row ")]
    need(len(lines) == 28 and emitted == [ref.prefix(k)+r for k in (A, B) for r in ref.ROWS],
         "native origin, floor or numbering")
    trace = dict(native=[s.decode().strip() for s in lines], sessions=[], decisions=[], queries=[])
    reader = ep.Reader()
    saved = []
    for i, key in enumerate([A, B]):
        control = plain.Explicit(key)
        need(reader.open(key, 4).state == "opened", "explicit selection")
        need(status(reader.open(C, 4)) == ("rejected", "active"), "implicit switch")
        if i:
            need(status(reader.current(A, 0)) == ("rejected", "wrong_origin"), "stale cache")
            need(status(reader.advance(A, 30*MS)) == ("rejected", "wrong_origin"), "old clock")
            need(reader.current(B, 0).reason == "not_visible", "inherited result")
        position = floor = 0
        if i:
            offers = list(ref.probes())
        else:
            offers = [(f"A{n+1}", p, n, now)
                      for n, (p, now) in enumerate(zip(emitted[:4], (0, 9*MS, 10*MS, 12*MS)))]
        for name, packet, wanted_position, wanted_floor in offers:
            if wanted_floor == 9*MS and floor == MS:
                need(reader.advance(key, wanted_floor).state == "advanced", "advance")
                control.node.advance(wanted_floor)
                need(reader.current(key, wanted_floor).state == "expired", "age without a row")
                floor = wanted_floor
            need((position, floor) == (wanted_position, wanted_floor), "reference input")
            if name == "old":
                need(packet == emitted[0], "old emission")
            elif name in ("new", "late", "third", "tie"):
                need(packet == emitted[4+position], "new emission")
            expected = ref.reference(key, packet, position, floor)
            ordinary = control.receive(packet)
            actual = reader.feed(packet)
            need(status(actual) == ordinary == expected, name)
            trace["decisions"].append([name, *ordinary, *status(actual)])
            if actual.row:
                position += 1
                floor = actual.row["visible"]
                need(actual.origin == key and actual.row["seq"] == position, "identity")
                need((actual.row["value"], actual.state) == (40+position, ref.EVENTS[position-1]),
                     "payload")
                actual.row["value"] = -1  # never permit users to mutate the owned value
                latest = reader.current(key, floor)
                if actual.state == "late":
                    need(status(latest) == ("expired", "age"), "stale fallback")
                else:
                    need(latest.row["value"] == 40+position, "internal alias")
            elif not position:
                need(reader.current(key, floor).reason == "not_visible", "pre-admission side effect")
        closed, receipt = reader.finish(key)
        need(closed.state == "sealed" and reader.current(key, floor).row is None, "post close")
        need(tuple(receipt) == control.finish() == (ref.ARCHIVE, ref.seal(key), ref.pin(key)),
             "different history or scope")
        saved.append(receipt)
        trace["sessions"].append(dict(key=key, seal=receipt.seal.decode().strip(), pin=receipt.pin,
                                      bytes=len(receipt.archive), sha256=sha256(receipt.archive).hexdigest()))
        need(status(reader.open(key, 4)) == ("rejected", "successor"), "old generation")
        if not i:
            need(status(reader.open(C, 4)) == ("rejected", "successor"), "skipped generation")
            need(status(reader.open((8, 11, 2), 4)) == ("rejected", "successor"), "wrong owner")

    need(reader.open(C, 4).state == "opened" and reader.current(C, 0).reason == "not_visible", "same clock")
    need(status(reader.abandon(C)) == ("unknown", "abandoned"), "explicit abandon")
    need(reader.finish(C)[1] is None, "abandoned recording")
    for name, *args in ref.reviews():
        expected = ref.history_reference(*args)
        ordinary = plain.inspect(*args)
        answer = ep.review(*args)
        actual = (*status(answer), answer.row["seq"] if answer.row else None)
        need(actual == ordinary == expected, (name, actual, ordinary, expected))
        if answer.row:
            need(answer.origin == args[0] and answer.row["event"] == "history" and
                 answer.row["value"] == 40 + answer.row["seq"], "history promoted")
        trace["queries"].append([name, *ordinary, *actual])

    # A byte-identical copy cannot prove physical file origin. Explicitly keep
    # the negative result: B's trusted selection and seal still match copy A.
    alias = ep.review(B, saved[1].pin, saved[0].archive, saved[1].seal, 12*MS)
    need(alias.state == "history" and saved[0].archive == saved[1].archive, "copy boundary")
    trace["copy_A_with_B_credentials"] = alias._asdict()
    return trace


def faults():
    reader = ep.Reader()
    out = {}

    def check(name, result, state, reason):
        need(status(result) == (state, reason), name)
        out[name] = list(status(result))

    check("no_key", reader.open(None, 4), "unknown", "origin_missing")
    for name, key, count in [("bool", (7, True, 1), 4), ("zero", (0, 11, 1), 4),
                             ("oversized", A, 65), ("empty", A, 0)]:
        check(name, reader.open(key, count), "rejected", "selection")
    need(reader.open(A, 4).state == "opened", "first")
    check("unknown_version", reader.feed(b"RNE2 7 11 1 " + ref.ROWS[0]), "rejected", "frame")
    check("bare_broken", reader.feed(b"RN1 broken\n"), "rejected", "frame")
    check("future", reader.feed(ref.prefix(B)+ref.ROWS[0]), "rejected", "wrong_origin")
    need(reader.feed(ref.prefix(A)+ref.ROWS[0]).state == "measurement", "probe row")
    check("no_tick", reader.current(A), "unknown", "time_missing")
    check("future_query", reader.current(A, 2*MS), "unknown", "advance_required")
    check("past_query", reader.current(A, 0), "rejected", "past_query")
    check("missing_time", reader.advance(A, None), "unknown", "time_missing")
    check("missing_cached", reader.current(A, MS), "unknown", "time_missing")
    check("uncertain_stream", reader.feed(ref.prefix(A)+ref.SLOW), "unknown", "time_missing")
    check("missing_file", ep.review(A, ref.pin(A), None, ref.seal(A), MS),
          "unknown", "archive_missing")
    check("empty_file", ep.review(A, ref.pin(A), b"", ref.seal(A), MS), "rejected", "archive")
    need(reader.advance(A, MS).state == "advanced" and reader.current(A, MS).state == "current",
         "explicitly restore time")
    check("same_capture", reader.feed(ref.prefix(A)+b"RN1 lab 3 2 0 9000000 49\n"),
          "rejected", "capture_order")
    need(reader.advance(A, 9*MS).state == "advanced", "advance")
    check("missing_feedback", reader.feed(ref.prefix(A)+ref.SLOW), "rejected", "visibility_order")
    check("latched", reader.current(A), "rejected", "closed")
    need(reader.finish(A)[1] is None, "faulted history")
    need(reader.open(B, 4).state == "opened", "second")
    check("first_after_fault", reader.feed(ref.prefix(B)+ref.ROWS[0]), "measurement", "row")
    check("wrong_close", reader.finish(A)[0], "rejected", "wrong_origin")
    decision, data = reader.finish(B)
    check("short", decision, "unknown", "incomplete")
    need(data is None, "incomplete seal")
    need(reader.open(C, 1).state == "opened", "third")
    reader.feed(ref.prefix(C)+ref.ROWS[0])
    check("over_count", reader.feed(ref.prefix(C)+ref.ROWS[1]), "rejected", "limit")
    check("reader_rewind", reader.advance(C, 0), "rejected", "visibility_order")
    need(reader.finish(C)[1] is None, "clock fault seal")
    d = (7, 14, 4)
    need(reader.open(d, 1).state == "opened", "fourth")
    reader.feed(ref.prefix(d)+ref.ROWS[0])
    reader.advance(d, None)
    result, uncertain = reader.finish(d)
    check("missing_close_time", result, "unknown", "time_missing")
    need(uncertain is None, "unknown time sealed")
    for name, evidence in [
            ("seal_version", ref.seal(A).replace(b"RNE1", b"RNE2")),
            ("seal_count", ref.seal(A).replace(b"H 4", b"H 3")),
            ("early_close", ref.seal(A).replace(b"12000000", b"11999999")),
            ("seal_tail", ref.seal(A)+b"\n")]:
        check(name, ep.review(A, sha256(evidence).hexdigest(), ref.ARCHIVE, evidence, MS),
              "rejected", "evidence_mismatch")
    return out


def previous(folder):
    # Reconstruct the exact old fixture from published lines when validating a
    # source checkout. Never assign it a new epoch or re-run its producer.
    report = json.loads((ROOT / "evidence/rn1-order-example.json").read_bytes())["checked_example"]
    body = "".join(s + "\n" for s in report["rows"]).encode("ascii")
    raw = b"RN1-HISTORY\n" + body + b"END " + sha256(body).hexdigest().encode() + b"\n"
    need(sha256(raw).hexdigest() == report["archive_sha256"] == ref.OLD, "previous digest")
    path = folder / "legacy.rn1"
    path.write_bytes(raw)
    rows = observation_entry.history(path)
    unbound = ep.review(None, None, raw, None, 108)
    need(len(rows) == 4 and all(r["event"] == "history" for r in rows), "legacy")
    need(path.read_bytes() == raw and status(unbound) == ("unknown", "evidence_missing"),
         "fabricated epoch")
    return dict(sha256=ref.OLD, bytes=len(raw), legacy_rows=len(rows), scoped=status(unbound))


def cli(folder):
    root = folder / "clean source"
    for name in FILES:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, root / name)

    def invoke(args, code):
        command = [sys.executable, "-I", "-B", "-S", "examples/rn1_epoch.py", *args]
        p = subprocess.run(command, cwd=root, input=b"", capture_output=True, timeout=150)
        need(p.returncode == code and not p.stderr, (args, p.returncode, p.stderr[:180]))
        event = json.loads(p.stdout)
        need(not event["current"] and event["processing"] == "unknown" and not event["retry"],
             "unexpected evidence")
        return event

    result = invoke(["record", "7"], 0)
    store = root / "build/rn1-epoch/7"
    need(result["state"] == "recorded" and len(result["sessions"]) == 2, "demo")
    snapshot = {p.name: p.read_bytes() for p in store.iterdir()}
    checks = {}
    for key, run_info in zip((A, B), result["sessions"], strict=True):
        step = key[2]
        ticket = run_info["selector"]
        need(ticket == "%d:%d:%d:%s" % (*key, ref.pin(key)), "computed selector")
        need(tuple(run_info["events"]) == ref.EVENTS and
             run_info["old_first"] == (None if step == 1 else "wrong_origin"), "demo events")
        need(snapshot[f"{step}.rn1"] == ref.ARCHIVE and snapshot[f"{step}.seal"] == ref.seal(key),
             "demo recording")
        need(len(observation_entry.history(store / f"{step}.rn1")) == 4, "old reader")
        costs = (len(ref.RAW) + 4*len(ref.prefix(key)), len(b"7 11 1 9000000\n"),
                 len(ref.ARCHIVE), len(ref.seal(key)), len(ticket))
        need(tuple(run_info[k] for k in ("frame_B", "progress_B", "archive_B", "seal_B",
                                         "selector_B")) == costs, "counted bytes")
        for at in (8, 10, 12, 13):
            data = invoke(["read", ticket, str(at)], 3 if at == 13 else 0)
            outcome = (data["state"], data["reason"], data["row"]["seq"] if data["row"] else None)
            need(outcome == ref.history_reference(key, ref.pin(key), ref.ARCHIVE,
                                                   ref.seal(key), at*MS), "recovery")
            checks[f"{step}@{at}ms"] = list(outcome)
    need(invoke(["record", "7"], 2)["reason"] == "already_exists", "overwrite")
    need(invoke(["read", "7:12:2:"+ref.pin(A), "12"], 2)["reason"] == "evidence_mismatch",
         "old pin")
    need(invoke(["read", "7:12:2:bad", "12"], 2)["reason"] == "selection", "bad selector")
    need(snapshot == {p.name: p.read_bytes() for p in store.iterdir()}, "prior file mutated")
    # Only disposable copies for negative file cases. Originals stay byte-identical.
    other = store.parent / "8"
    other.mkdir()
    missing = ["read", "8:11:1:"+ref.pin(A), "12"]
    need(invoke(missing, 3)["reason"] == "archive_missing", "absent archive")
    (other / "1.rn1").write_bytes(ref.ARCHIVE)
    need(invoke(missing, 3)["reason"] == "evidence_missing", "absent evidence")
    (other / "1.seal").write_bytes(ref.seal(A))
    need(invoke(missing, 2)["reason"] == "evidence_mismatch", "copied evidence")
    return dict(record=result, reopened=checks, original_files_unchanged=True,
                missing=["archive_missing", "evidence_missing"],
                refused=["already_exists", "evidence_mismatch", "selection", "copied_evidence"])


if __name__ == "__main__":
    report = environment()
    before = json.loads((ROOT / "evidence/rn1-epoch-before.json").read_bytes())
    need(report["cases_sha256"] == before["cases_sha256"], "frozen cases")
    report["sources"] = {n: sha256((ROOT / n).read_bytes()).hexdigest() for n in
                         (*FILES, "tests/rn1_epoch.cpp", "tests/rn1_epoch.py",
                          "tests/rn1_epoch_plain.py")}
    with setup() as temp:
        location = Path(temp)
        report["comparison"] = compare(location)
        report["faults"] = faults()
        report["legacy"] = previous(location)
        report["cli"] = cli(location)
    need(not location.exists(), "workspace not cleaned")
    print(json.dumps(report, indent=2))
