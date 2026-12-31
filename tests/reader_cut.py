# SPDX-License-Identifier: MIT
"""Exercise relative cuts and the independently wider RN1 clock. No downloads."""
import argparse
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import reader_window as check
from reader_window import REQUEST, adapter, digest, epoch, need, ref, rn
from rn1_order import PINS, client, verify_zip

# Independent source specification, not constants imported from either reader.
H = 9_007_199_254_000_000
M = 9_007_199_254_740_991
A = 9_007_199_254
MS = 1_000_000
BEFORE = {
    "tools/reader_window.py": "d3a50b0685ea9c721ee3a808345051e5fd17442c85ff83eba864b46241f58467",
    "tests/reader_window_reference.py": "b2f65789c8915e73c5810365bf6bf9dab3b3efb1bab3f56d92748c5c074b48cd",
}


def high_example():
    raw = check.PATH.read_bytes()
    need(digest(raw) == REQUEST["pin"], "original example")
    data = json.loads(raw)
    data.update(start_ms=A-8, end_ms=A-5, at_ns=H)
    # Write new synthetic inputs. Source milliseconds remain integral.
    for row in data["rows"]:
        for name in ("capture_ms", "visible_ms"):
            row[name] += A-14
        delta = H-14*MS-1
        for name in ("ready_ns", "processed_ns", "delivered_to_reader_ns"):
            row[name] = [n+delta for n in row[name]]
        for name in ("mapping_known_ns", "receipt_confirmed_ns", "evidence_known_ns"):
            row[name] += delta
    return data


def probes():
    for label, cut, state in [
            ("H-1", H-1, "history"), ("H", H, "history"), ("H+1", H+1, "rejected"),
            ("M-1", M-1, "rejected"), ("M", M, "rejected"), ("M+1", M+1, "rejected"),
            ("M+2", M+2, "rejected")]:
        data = dict(high_example(), at_ns=cut)
        yield label, data, cut, state
        yield "empty_"+label, dict(data, rows=[]), cut, "empty" if state == "history" else state

    edge = high_example()
    edge.update(start_ms=A, end_ms=A, rows=edge["rows"][:1])
    edge["rows"][0].update(capture_ms=A, visible_ms=A, receipt_confirmed_ns=H,
                           evidence_known_ns=H, mapping_known_ns=H,
                           ready_ns=[H, H], processed_ns=[H, H], delivered_to_reader_ns=[H, H])
    yield "capture_at_H", edge, H, "history"
    yield "missing_expected_cut", high_example(), None, "unknown"
    yield "other_cut", high_example(), H-1, "rejected"
    yield "quoted_cut", dict(high_example(), at_ns=str(H)), H, "rejected"
    yield "wrong_clock", dict(high_example(), clock="unix-ns"), H, "rejected"
    yield "too_many_ms", dict(high_example(), end_ms=A+1), H, "rejected"
    for name, change in [
            ("late_mapping", dict(mapping_known_ns=H+1, evidence_known_ns=H+1)),
            ("last_safe_fact", dict(mapping_known_ns=M, evidence_known_ns=M)),
            ("unsafe_fact", dict(mapping_known_ns=M+1, evidence_known_ns=M+1)),
            ("unsafe_visible", dict(visible_ms=A+1)),
            ("unsafe_interval", dict(ready_ns=[H-1, M+2]))]:
        data = high_example()
        data["rows"][-1].update(change)
        yield name, data, H, "rejected"


def projected(exe, before):
    reports, failures, histories = {}, [], {}
    for i, (label, data, cut, expected) in enumerate(probes(), 1):
        # A matching test digest isolates semantic checks. Never repin a received file.
        raw = ref.encoded(data)
        req = dict(REQUEST, origin=(9, 2, i), at_ns=cut, pin=digest(raw))
        state = ref.compare(raw, **req)[0]
        if state != expected:
            failures.append(label)
        answer = check.check(raw, req, state if before else expected, exe=exe, cli=True)
        if expected == "history":
            first = "expired_then" if label == "H" else "eligible_then"
            ages = [first] if label == "capture_at_H" else [first, "eligible_then"]
            need(answer["ages"] == ages, "wrong local age")
            histories[label] = adapter.receive(raw, **req).index.archive
        if not before and cut in (H+1, M-1, M, M+1, M+2):
            reason = "archive_cutoff" if cut <= M else "integer_range"
            need(answer["reason"] == reason, "wrong bound")
        reports[label] = dict(expected=expected, ordinary=state, input_sha256=req["pin"], **answer)
    need(before or not failures, failures)
    return dict(decisions=reports, mismatches=failures), histories


def local_clocks(exe):
    """Use only native batch IDs here. A valid RN1 time need not be a valid cut."""
    answers, archives = {}, {}
    for i, t in enumerate((M, M+1, 2**63-1, 2**63), 1):
        key = (12, 1, i)
        body = f"RN1 lab 3 1 {t} {t} 4\n".encode()
        archive = b"RN1-HISTORY\n"+body+b"END "+digest(body).encode()+b"\n"
        archives[f"native_{t}"] = archive
        expected = ("RNE1 %d %d %d " % key).encode()+body
        args = f"12 1 {i} {t} 1\n{t} 4\n".encode()
        p = subprocess.run([exe], input=args, capture_output=True, timeout=10)
        reader = epoch.Reader()
        need(reader.open(key, 1).state == "opened", "local selection")
        event = reader.feed(expected)
        done, index = reader.finish(key)
        if t == 2**63:
            need(p.returncode == 2 and not p.stdout and not p.stderr, "native overflow")
            need(event.state == "rejected" and done.state == "unknown" and index is None,
                 "reader overflow")
        else:
            need(p.returncode == 0 and not p.stderr and p.stdout == expected, "framing")
            need(event.state == "measurement" and done.state == "sealed"
                 and index.archive == archive, "recording")
            result = epoch.review(key, index.pin, archive, index.seal, t)
            need(result.state == "history" and result.row["visible"] == t, "local clock")
        answers[str(t)] = dict(cpp_exit=p.returncode, feed=event.state, close=done.state)
    return answers, archives


def old_clients(assets, histories):
    answers = {}
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as place:
        for version, pin in PINS.items():
            kit = assets.resolve() / f"rove-room-sdk-{version}.zip"
            count = verify_zip(kit, version)
            results = {}
            for label, raw in histories.items():
                answer = client(kit, "history", raw, Path(place))
                if label == f"native_{2**63}":
                    need(answer == {"rejected": "bad kind, sequence or clock"}, "overflow read")
                else:
                    need(answer == {"rows": list(rn.history(raw.splitlines(True)))}, "old reader")
                results[label] = answer
            need(digest(kit.read_bytes()) == pin, "kit changed")
            answers[version] = dict(zip_sha256=pin, components=count, reads=results)
    return answers


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--before", action="store_true", help="original reader pair only")
    group.add_argument("--kits", type=Path, help="directory holding both pinned Room preview ZIPs")
    args = parser.parse_args()
    paths = [*BEFORE, "docs/READER-CUT-PLAN.md", "examples/reader-window.json",
             "tests/reader_cut.py", "tests/reader_window.py", "tests/reader_window_native.cpp",
             "tools/rn1_epoch.py", "tools/rove_node.py", "src/experimental/rove/rn1_epoch.hpp",
             "src/experimental/rove/rn1_order.hpp", "tests/first_batch.py", "tests/rn1_order.py",
             "tests/room_bash_trial.py", "tools/room_trial.py"]
    sources = {n: digest((ROOT / n).read_bytes()) for n in paths}
    out = dict(os=platform.system(), arch=platform.machine(), python=platform.python_version(),
               before=args.before, sources=sources)
    if args.before:
        need(all(sources[p] == h for p, h in BEFORE.items()), "use the original pair")
        out["windows"], _ = projected(None, True)
    else:
        with check.compiler() as exe:
            out["windows"], archives = projected(exe, False)
            out["native"], native = local_clocks(exe)
        out.update(compiler=subprocess.check_output(["g++", "-dumpfullversion"], text=True).strip(),
                   flags=check.FLAGS, kits=None)
        if args.kits:
            out["kits"] = old_clients(args.kits, {**archives, **native})
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
