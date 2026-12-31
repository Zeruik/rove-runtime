# SPDX-License-Identifier: MIT
"""Replay the frozen grant stream without giving the receiver any read-side token or outcome."""
import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import binding_cases as fixed
from binding_cases import Ledger, digest, encode, parts, reply, require, selection, split_frame
from tools.binding_cache import BindingCache

LOCK = ROOT / "evidence/binding-baseline.json"
PIN = "cf3ec89ad8e78a3a7b6d136c723b1d5113f9146c03116220e407f04bc9ba7ce5"


def request(step):
    if step.op == "bind":
        token = step.token.encode("ascii")
        return encode(["B", step.key, step.now, step.until, step.fields, len(token)]) + token
    if step.op == "revoke":
        return encode(["X", step.key, step.now])
    require(step.op == "read")
    return encode(["C", step.key, step.now, step.fields, step.origin, len(step.data)]) + step.data


def dispatch(table, blob):
    # Only the bytes counted for this call cross the synthetic interface.
    (tag, key, now, *args), raw = split_frame(blob)
    key = tuple(key)
    if tag == "C":
        fields, origin, size = args
        require(len(raw) == size)
        reason, answer = table.read(key, now, raw, origin=tuple(origin), **selection(fields))
        return reason, answer, reply(answer, reason)
    if tag == "B":
        until, fields, size = args
        require(len(raw) == size)
        reason = table.bind(key, now, until, binding=raw.decode("ascii"), **selection(fields))
    else:
        require(tag == "X" and not args and not raw)
        reason = table.revoke(key, now)
    return reason, None, encode([reason])


def exercise(series, control, examples):
    table = BindingCache(41)
    ledger, full, packed = Ledger(), Ledger(), Ledger()
    totals, states, used = Counter(), Counter(), set()
    maximum = retained = sent = received = 0
    events = []
    for step in series:
        before = table.usage[0]
        blob = request(step)
        diagnosis, answer, response = dispatch(table, blob)
        sent += len(blob)
        received += len(response)
        size, token_bytes = table.usage
        maximum, retained = max(size, maximum), max(token_bytes, retained)
        event = [step.now, step.op, diagnosis, len(blob), len(response), size, token_bytes]
        added = removed = 0
        if step.op != "read":
            require(answer is None and diagnosis == step.expected)
            ledger.record(blob, response, action=step.op)
            if diagnosis == "bound":
                added = 1
                totals["bound"] += 1
            elif diagnosis == "revoked":
                removed = 1
                totals["revoked"] += 1
            else:
                totals["refused_controls"] += 1
        else:
            require(diagnosis == step.lookup)
            first = fixed.reference(step, "F", full)
            second = fixed.reference(step, "P", packed)
            require(parts(first) == parts(answer) == parts(second))
            report, index = answer
            state = report["state"]
            result = [step.now, state, report["reason"], digest(b"".join(parts(answer)))]
            require(control["read_results"][totals["reads"]] == result)
            ledger.record(blob, response, answer=answer, data=step.data)
            event.extend(result[1:])
            totals["reads"] += 1
            states[state] += 1
            if diagnosis == "hit":
                totals["hits"] += 1
                totals["repeat_hits"] += int(step.key in used)
                used.add(step.key)
                totals["rejected_hits"] += int(state == "rejected")
            else:
                require(state == "unknown" and index is None and not report.get("rows"))
                totals["misses"] += 1
            if state == "history":
                name = report["record"]["id"]
                entry = index.archive, report["selection"]["at_ns"]
                require(examples.setdefault(name, entry) == entry)
        expired = before + added - removed - size
        require(0 <= expired <= before)
        totals["expired"] += expired
        events.append(event)
    require(table.usage == (0, 0) and totals["bound"] == totals["expired"] + totals["revoked"])
    require(totals["reads"] == totals["hits"] + totals["misses"] == len(control["read_results"]))
    require(control["full"] == full.summary() and control["packed"] == packed.summary())
    cost = ledger.summary()
    require(cost["total_B"] == sent + received)
    for key in ("result_sha256", "report_B", "archive_B", "seal_B", "window_B"):
        require(cost[key] == control["full"][key] == control["packed"][key])
    counters = {k: totals[k] for k in ("reads", "hits", "repeat_hits", "rejected_hits", "misses",
                                       "bound", "expired", "revoked", "refused_controls")}
    return dict(counts=counters, states=dict(states), peak_slots=maximum, peak_token_B=retained,
                sent_B=sent, received_B=received, cache=cost,
                delta_full_B=cost["total_B"]-control["full"]["total_B"],
                delta_packed_B=cost["total_B"]-control["packed"]["total_B"], events=events)


def boundaries():
    """Separate guard checks, excluded from the six predeclared byte traces."""
    data = fixed.fixtures()["a"]
    fields = selection(fixed.profile("a"))
    old, new = (41, 1, 1), (42, 1, 1)
    args = dict(fields, binding=fixed.TOKENS["a"])
    table = BindingCache(42, capacity=1)
    checks = {}

    def inspect(name, key, now, expected, **overrides):
        kw = dict(fields, origin=(36, 1, len(checks)+1))
        kw.update(overrides)
        status, handoff = table.read(key, now, data, **kw)
        require((status, handoff.report["state"]) == expected)
        require(handoff.report["retry"] is False and handoff.report["current"] is False)
        if expected[1] != "history":
            require(handoff.index is None)
        checks[name] = list(expected)

    inspect("no_restore", new, 1, ("unbound", "unknown"))
    require(table.bind(new, 2, 9, **args) == "bound")
    inspect("old_session", old, 200, ("session", "unknown"))
    inspect("out_of_capacity", (42, 2, 1), 3, ("key", "unknown"))
    inspect("boolean_slot", (42, True, 1), 3, ("key", "unknown"))
    inspect("missing_id", new, 4, ("missing", "unknown"), record_id=None)
    inspect("float_cut", new, 5, ("scope", "unknown"), at_ns=14_000_000.0)
    inspect("different_reader", new, 6, ("scope", "unknown"), scope=("paper", "box", "second", "light"))
    inspect("separate_grant", new, 8, ("hit", "history"))
    inspect("equal_deadline", new, 9, ("expired", "unknown"))
    inspect("rewind", new, 8, ("step", "unknown"))
    require(table.bind(new, 10, 15, **args) == "generation")
    next_key = (42, 1, 2)
    require(table.bind(next_key, 11, 15, **dict(args, at_ns=14_000_001)) == "record_cutoff")
    inspect("late_registration_refused", next_key, 12, ("generation", "unknown"))
    # A consistent substitution at the source cannot be detected from this evidence alone.
    replacement = args["binding"].replace(":14:", ":15:")
    new_pin = digest(replacement.encode("ascii"))
    require(table.bind(next_key, 13, 17, **dict(args, binding=replacement, binding_pin=new_pin)) == "bound")
    inspect("both_replaced", next_key, 14, ("hit", "history"), binding_pin=new_pin)
    require(table.revoke(next_key, 15) == "revoked" and table.revoke(next_key, 16) == "already_revoked")
    require(table.usage == (0, 0))
    return checks


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kits", type=Path, help="directory with both original Room SDK ZIPs")
    args = parser.parse_args()
    lock = LOCK.read_bytes()
    require(digest(lock) == PIN and (json.dumps(fixed.freeze(), indent=2)+"\n").encode() == lock)
    controls = json.loads(lock)["runs"]
    examples = {}
    runs = {name: exercise(series, controls[name], examples) for name, series in fixed.traces().items()}
    require(set(runs) == set(controls) and set(examples) == {"item-a", "item-b", "item-d"})
    paths = ["tools/binding_cache.py", "tests/binding_reuse.py"]
    compatibility = None
    if args.kits:
        from record_window import kits
        paths.extend(["tests/record_window.py", "tests/room_bash_trial.py",
                      "tests/rn1_order.py", "tests/first_batch.py"])
        # The original kit reader creates its private temporary directory under build/.
        build = ROOT / "build"
        require(not build.is_symlink())
        build.mkdir(exist_ok=True)
        compatibility = kits(args.kits, examples)
    print(json.dumps(dict(os=platform.system(), arch=platform.machine(), python=platform.python_version(),
                          baseline_sha256=PIN, sources={p: digest((ROOT/p).read_bytes()) for p in paths},
                          event_columns=["step", "op", "diagnosis", "request_B", "response_B",
                                         "active", "retained_token_B", "state_if_read",
                                         "reason_if_read", "result_sha256_if_read"],
                          runs=runs, unmetered_checks=boundaries(), kits=compatibility), indent=2))


if __name__ == "__main__":
    main()
