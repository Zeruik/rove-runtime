# SPDX-License-Identifier: MIT
"""Frozen synthetic record selections and an ordinary RN1 caller. No new reader import."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import reader_window_reference as ref

BASE = ROOT / "examples/reader-window.json"
PIN = "105234fee9ba8fe6984c3799c028b37b19950b3ffdb790f683bcdafa16d3c0ca"
BOUND = 15_000_000


def digest(data):
    return sha256(data).hexdigest()


def cases():
    original = BASE.read_bytes()
    ref.require(digest(original) == PIN)
    window = json.loads(original)
    ref.require(ref.encoded(window) == original)
    trials = {}

    def add(label, state, cut=BOUND, *, empty=False, source="page-a", ms="15",
            version="RQB1", unit="sim-ms", missing=None, change=None, **overrides):
        body = dict(window, at_ns=cut, rows=[] if empty else window["rows"])
        if cut == 0:
            body.update(start_ms=0, end_ms=0)
        raw = ref.encoded(body)
        token = ":".join((version, source, unit, ms, digest(raw)))
        args = dict(scope=("paper", "box", "review", "light"), clock=("paper-us", "us", 6),
                    origin=(24, 5, len(trials)+1), at_ns=cut, record_id=source,
                    binding=token, binding_pin=digest(token.encode("ascii")))
        if missing:
            args[missing] = None
        if change == "swap_time":
            args["binding"] = token.replace(":15:", ":16:")
        if change == "swap_value":
            raw = raw.replace(b'"value":318', b'"value":319')
        args.update(overrides)
        ref.require(label not in trials)
        trials[label] = (raw, args, state)

    # Same projected bytes, different source records. Each input is bound separately.
    add("lesson", "history", 14_000_000, ms="14")
    for empty in (False, True):
        valid = "empty" if empty else "history"
        part = "empty_" if empty else ""
        add(part+"before", valid, BOUND-1, empty=empty)
        add(part+"equal", valid, BOUND, empty=empty)
        add(part+"after", "rejected", BOUND+1, empty=empty)
        add(part+"other_record", valid, BOUND+1, empty=empty, source="page-b", ms="16")
        ref.require(trials[part+"after"][0] == trials[part+"other_record"][0])
    add("empty_zero", "empty", 0, empty=True, ms="0")
    add("missing_binding", "unknown", missing="binding")
    add("missing_binding_pin", "unknown", empty=True, missing="binding_pin")
    add("missing_record", "unknown", missing="record_id")
    add("missing_cut", "unknown", missing="at_ns")
    add("different_record", "rejected", BOUND+1, source="page-b", ms="16", record_id="page-a")
    add("changed_query", "rejected", BOUND+1, change="swap_time")
    add("changed_value", "rejected", change="swap_value")
    add("wrong_epoch", "rejected", clock=("paper-us", "us", 7))
    add("wrong_unit", "rejected", unit="sim-ns")
    add("wrong_version", "rejected", version="RQB2")
    add("noncanonical_ms", "rejected", ms="015")
    add("query_too_large", "rejected", ms="9007199255", empty=True)
    return trials


def ordinary(raw, *, record_id, binding, binding_pin, scope, clock, origin, at_ns):
    """Use integer quotient and remainder, then the existing ordinary RN1 checks."""
    if raw is None or raw == b"" or any(v is None for v in
            (record_id, binding, binding_pin, scope, clock, origin, at_ns)):
        return "unknown", [], [], None, None
    try:
        ref.require(type(binding) is str and len(binding) <= 120)
        ref.require(digest(binding.encode("ascii")) == binding_pin)
        version, name, unit, limit, expected = binding.split(":")
        ref.require((version, unit, name) == ("RQB1", "sim-ms", record_id))
        ref.require(re.fullmatch("[a-z][a-z0-9-]{0,31}", name))
        ref.require(limit.isascii() and limit.isdecimal() and len(limit) <= 10)
        last = int(limit)
        ref.require(str(last) == limit and last <= 9_007_199_254)
        whole, fraction = divmod(ref.pos(at_ns), 1_000_000)
        ref.require(whole < last or (whole == last and fraction == 0))
        return ref.compare(raw, scope=scope, clock=clock, origin=origin, at_ns=at_ns, pin=expected)
    except (ValueError, TypeError):
        return "rejected", [], [], None, None


def freeze():
    from tools import reader_window as original
    paths = ("docs/RECORD-WINDOW-PLAN.md", "tests/record_window_cases.py",
             "tests/reader_window_reference.py", "tools/reader_window.py",
             "tools/rn1_epoch.py", "tools/rove_node.py", "examples/reader-window.json")
    entries = {}
    for label, (raw, args, expected) in cases().items():
        trial = ordinary(raw, **args)
        ref.require(trial[0] == expected)
        # Only compare the old profile when it has the original selection and window pin.
        before = None
        if label in ("before", "equal", "after", "other_record",
                     "empty_before", "empty_equal", "empty_after", "empty_other_record"):
            selection = {k: args[k] for k in ("scope", "clock", "origin", "at_ns")}
            before = original.receive(raw, pin=args["binding"].split(":")[-1], **selection)
            before = before.report["state"]
            ref.require(before == ("empty" if label.startswith("empty_") else "history"))
        entries[label] = dict(request=args, window_sha256=digest(raw), window_B=len(raw),
                              expected=expected, ordinary=trial[0], projection_only=before,
                              archive_sha256=digest(trial[3]) if trial[3] else None,
                              seal_sha256=digest(trial[4]) if trial[4] else None)
    return dict(sources={path: digest((ROOT / path).read_bytes()) for path in paths}, cases=entries)


if __name__ == "__main__":
    print(json.dumps(freeze(), indent=2))
