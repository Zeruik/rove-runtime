# SPDX-License-Identifier: MIT
"""Independently reduce RFC 011 raw results. Pipe one platform or pass JSONL files."""
from collections import Counter
import fileinput
import json
from statistics import median


def summarize(rows):
    by_key = {(r["platform"], r["paced"], r["mode"], r["rep"]): r for r in rows}
    assert len(by_key) == len(rows) and len({r["sha256"] for r in rows}) == 1
    platforms = sorted({r["platform"] for r in rows})
    assert platforms and len(rows) == 30 * len(platforms)
    print("|Host|Input|Mode|Reader|OK|Source late|Queue age|Overflow|Pause|Close|Timeout|Invalidated|Quarantine|Error|History|")
    print("|" + "---|" * 15)
    stages = []
    gates = []
    for host in platforms:
        for paced in (False, True):
            for mode in ("plain", "inline", "cold", "warm", "bounded"):
                group = [by_key[host, paced, mode, rep] for rep in range(3)]
                label = f"{host}|{'paced' if paced else 'burst'}|{mode}"
                for key, n in (("fast", 60), ("rh", 30), ("slow", 60)):
                    total = Counter()
                    for r in group:
                        reader = r["readers"][key]
                        seen, invoked, eligible, unknown = set(), set(), set(), set()
                        count = Counter()
                        for first, last, reasons in reader["gaps"]:
                            assert first <= last and sum(reasons.values()) == last-first+1
                            eligible.update(range(first, last+1))
                            count.update(reasons)
                        for seq, result, queue, dispatch, body, confirm, elapsed in reader["samples"]:
                            assert seq not in seen and seq not in eligible
                            seen.add(seq)
                            if body is not None:
                                assert queue+dispatch+body+confirm == elapsed
                                invoked.add(seq)
                            if result == "ok":
                                assert body is not None and elapsed < 20_000_000
                            if result in ("quarantined", "source_late", "queue_age"):
                                eligible.add(seq)
                            if result in ("invalidated", "callback_error", "timeout", "cancelled"):
                                unknown.add(seq)
                            count[result] += 1
                        assert seen | eligible == set(range(1, n+1))
                        assert count == reader["counts"] and sum(count.values()) == n
                        assert sorted(unknown) == reader["unknown"]
                        assert not eligible & (invoked | unknown)
                        assert len(eligible) == reader["eligible"]
                        if key == "slow" and mode != "plain":
                            first = reader["samples"][0]
                            assert first[0] == 1 and first[4] >= 100_000_000
                        if key == "slow" and mode == "bounded":
                            assert r["recovered"] == len(eligible) and unknown == {1}
                        if key != "slow" and mode == "bounded":
                            base = by_key[host, paced, "plain", r["rep"]]["readers"][key]
                            gates.append(count == base["counts"] == {"ok": n-2, "source_late": 2})
                        total.update(count)
                    columns = ["ok", "source_late", "queue_age", "overflow", "paused",
                               "closed", "timeout", "invalidated", "quarantined", "callback_error"]
                    assert not set(total).difference(columns)
                    h = sum(r["recovered"] for r in group) if key == "slow" else 0
                    print(f"|{label}|{key}|" + "|".join(str(total[c]) for c in columns) + f"|{h}|")
                if mode in ("cold", "warm"):
                    samples = [s for r in group for s in r["readers"]["fast"]["samples"]
                               if s[4] is not None]
                    later = [s for s in samples if s[0] > 1]
                    def us(values):
                        return f"{median(values)/1000:.1f}" if values else "n/a"
                    data = [us([r[k] for r in group]) for k in ("discovery", "warm")]
                    data.append(us([s[3] for s in samples if s[0] == 1]))
                    data += [str(len(later))] + [us([s[i] for s in later]) for i in range(2, 6)]
                    stages.append(f"|{label}|" + "|".join(data) + "|")
    print("\n|Host|Input|Mode|Discovery us|Prep us|First dispatch us|Later n|Queue us|Dispatch us|Body us|Return us|")
    print("|" + "---|" * 11)
    print("\n".join(stages))
    print(f"\nBounded fast reader comparisons passed {sum(gates)}/{len(gates)}.")
    return all(gates)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if not summarize([json.loads(line) for line in fileinput.input(encoding="ascii")]):
        raise SystemExit("coverage gate failed")
