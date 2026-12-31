# SPDX-License-Identifier: MIT
"""Run the offline record contract in Python, over stdin, and through the C++ writer."""
import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from record_window_cases import BOUND, cases, digest, freeze, ordinary, ref
from reader_window import FLAGS, check_native, compiler, need
from rn1_order import PINS, client, verify_zip
from tools import record_window as reader

LOCK = ROOT / "evidence/record-window-before.json"
LOCK_PIN = "3eb1d6ac5907133cb8955255dfc4f8744b9151bc09635fccadc54f21f6a939cb"


def cli(raw, args, report):
    command = [sys.executable, "-I", "-B", "-S", "tools/record_window.py",
               "--scope", *args["scope"], "--clock", *map(str, args["clock"]),
               "--local", *map(str, args["origin"])]
    for name, flag in (("record_id", "--record"), ("binding", "--binding"),
                       ("binding_pin", "--binding-sha256"), ("at_ns", "--at-ns")):
        if args[name] is not None:
            command.extend([flag, str(args[name])])
    p = subprocess.run(command, input=raw, capture_output=True, cwd=ROOT, timeout=15)
    code = {"empty": 0, "history": 0, "rejected": 2, "unknown": 3}[report["state"]]
    need(p.returncode == code and p.stdout == ref.encoded(report) and not p.stderr, "CLI")
    return dict(exit=code, bytes=len(p.stdout), sha256=digest(p.stdout))


def inspect(label, trial, exe, histories):
    raw, args, expected = trial
    state, rows, ages, archive, seal = ordinary(raw, **args)
    report, index = reader.receive(raw, **args)
    need(expected == state == report["state"], label)
    need(report["schema"] == "rove.record-references/1" and report["current"] is False
         and report["downstream_delivery_ns"] is None and report["retry"] is False, label)
    summary = dict(ordinary=state, state=report["state"], reason=report["reason"],
                   cli=cli(raw, args, report), projection_B=len(raw),
                   binding_B=len(args["binding"] or ""), held_id_B=len(args["record_id"] or ""),
                   held_pin_B=len(args["binding_pin"] or ""))
    if state in ("rejected", "unknown"):
        need(index is None and archive is None and seal is None and
             set(report) == {"state", "schema", "reason", "current", "downstream_delivery_ns",
                             "retry"}, "partial result "+label)
        return summary

    fields = args["binding"].split(":")
    need(report["record"] == dict(id=args["record_id"], binding_sha256=args["binding_pin"],
                                  selection_at_ms=int(fields[3])), label)
    source = json.loads(raw)
    selection = {k: v for k, v in source.items() if k not in ("schema", "rows", "downstream_delivery_ns")}
    need(report["selection"] == dict(selection, window_sha256=digest(raw)), "selection "+label)
    if state == "empty":
        need(index is None and archive is None and seal is None and report["rows"] == []
             and report["row_clock_verified"] is False and report["reason"] == "no_supported_rows"
             and "local_origin" not in report and "seal_sha256" not in report, "empty "+label)
        return summary

    need(report["row_clock_verified"] and report["local_origin"] == list(args["origin"]), label)
    need(index.archive == archive and index.seal == seal and
         index.pin == report["seal_sha256"] == digest(seal), "history "+label)
    expected_rows = [dict(rn1_seq=i, reference_age=age, observation=r)
                     for i, (age, r) in enumerate(zip(ages, rows, strict=True), 1)]
    need(ref.encoded(report["rows"]) == ref.encoded(expected_rows), label)
    need(ages == ["expired_then", "eligible_then"], "strict eight ms "+label)
    need(archive.splitlines()[1:3] == [
        f"RN1 lab 3 1 6000000 {args['at_ns']} 1".encode(),
        f"RN1 lab 3 2 8000000 {args['at_ns']} 4".encode()], "capture or visible time "+label)
    histories[label] = (archive, args["at_ns"])
    summary.update(ages=ages, archive_B=len(archive), seal_B=len(seal),
                   archive_sha256=digest(archive), seal_sha256=digest(seal),
                   native_frame_B=check_native(exe, args, rows, archive))
    return summary


def limits(trials):
    # These synthetic facts are visible to the test only. The receiver gets no cause.
    raw, args, _ = trials["empty_equal"]
    full = json.loads(trials["equal"][0])
    outputs = {}
    for label, knowledge, withdrawal, confirmed in [
            ("late", BOUND+1, None, True), ("withdrawn", BOUND, BOUND, True),
            ("no_receipt", BOUND, None, False)]:
        supported = [r for r in full["rows"] if confirmed and knowledge <= BOUND and
                     (withdrawal is None or BOUND < withdrawal) and r["ready_ns"][1] <= BOUND]
        projected = ref.encoded(dict(full, rows=supported))
        need(projected == raw, label)
        report, index = reader.receive(projected, **args)
        need(index is None and ordinary(projected, **args)[0] == report["state"] == "empty", label)
        outputs[label] = digest(ref.encoded(report))
    need(len(set(outputs.values())) == 1, "guessed an exclusion cause")

    # Same ID and window. If the verifier's separately held digest is also replaced,
    # neither path can establish that the original query time was 15 rather than 16.
    raw, changed, _ = trials["changed_query"]
    both = dict(changed, binding_pin=digest(changed["binding"].encode("ascii")))
    need(reader.receive(raw, **changed).report["reason"] == "binding_digest", "stale pin")
    status = reader.receive(raw, **both).report["state"]
    need(ordinary(raw, **both)[0] == status == "history", "unexpected authentication claim")
    return dict(empty_report_sha256=outputs, simultaneous_token_and_pin_change=status)


def kits(folder, histories):
    results = {}
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as tmp:
        for version, pin in PINS.items():
            path = folder.resolve() / f"rove-room-sdk-{version}.zip"
            count = verify_zip(path, version)
            reads = {}
            for label, (archive, at) in histories.items():
                reply = client(path, "history", archive, Path(tmp))
                expected = [dict(schema="RN1", event="history", source="lab", kind=3,
                                 unit="batch", seq=i, value=n, capture=t, visible=at)
                            for i, n, t in [(1, 1, 6000000), (2, 4, 8000000)]]
                need(reply == {"rows": expected}, "old reader "+label)
                reads[label] = reply["rows"]
            need(digest(path.read_bytes()) == pin, "kit changed")
            results[version] = dict(zip_sha256=pin, components=count, reads=reads)
    return results


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--kits", type=Path, help="directory with both original Room preview ZIPs")
    args = p.parse_args()
    frozen = LOCK.read_bytes()
    need(digest(frozen) == LOCK_PIN and (json.dumps(freeze(), indent=2)+"\n").encode() == frozen,
         "frozen observations or ordinary caller changed")
    trials = cases()
    histories = {}
    with compiler() as exe:
        checks = {name: inspect(name, case, exe, histories) for name, case in trials.items()}
    for name in ("after", "empty_after"):
        need(checks[name]["reason"] == "record_cutoff", "missing local bound")
    paths = ("tools/record_window.py", "tests/record_window.py", "tests/reader_window.py",
             "tests/reader_window_native.cpp", "src/experimental/rove/rn1_epoch.hpp",
             "src/experimental/rove/rn1_order.hpp", "tools/room_trial.py",
             "tests/room_bash_trial.py", "tests/rn1_order.py", "tests/first_batch.py")
    result = dict(os=platform.system(), arch=platform.machine(), python=platform.python_version(),
                  compiler=subprocess.check_output(["g++", "-dumpfullversion"], text=True).strip(),
                  flags=FLAGS, frozen_sha256=LOCK_PIN, sources={n: digest((ROOT/n).read_bytes()) for n in paths},
                  checks=checks, limits=limits(trials), kits=kits(args.kits, histories) if args.kits else None)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
