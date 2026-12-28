# SPDX-License-Identifier: MIT
"""Independent PPC-2 score oracle. Scores are independent of the native program and timing counters."""
import argparse
import json
import math
from functools import lru_cache
from itertools import product
from pathlib import Path

SYSTEMS = ("windows", "wsl")
MODES = ("observations", "persistence", "velocity", "guarded")
SEEDS = (11, 37, 83)
WAVES = ("smooth", "step", "noise")
FAULTS = ("clean", "drift", "loss")
N = 8192


@lru_cache(maxsize=9)
def signal(seed, wave):
    # One-based capture indices. Generate even the missing captures and N+1.
    values = [None]
    state = seed
    for i in range(1, N + 2):
        k = i + seed
        if wave == "smooth":
            value = 20 + 2 * math.sin(math.tau * (k % 64) / 64)
        elif wave == "step":
            value = 20 + 3 * ((k // 31) % 2)
        else:
            state = (1664525 * state + 1013904223) % (1 << 32)
            value = 20 + ((state >> 24) - 128) / 128
        values.append(value)
    return values


@lru_cache(maxsize=108)
def score(mode, seed, wave, fault):
    truth = signal(seed, wave)
    # For this schedule, i is visible before capture i+1 whenever i is
    # delivered. Only adjacent delivered pairs can issue. No hint can last
    # into the next decision, and drift always violates the exact step.
    observed = None
    previous_hint = None
    expired = received = corrected = 0
    all_errors, hint_errors, paired_errors = [], [], []
    for i in range(1, N + 1):
        lost = fault == "loss" and i % 29 in (8, 9, 10)
        hint = None
        if not lost:
            received += 1
            corrected += int(previous_hint is not None)
            adjacent = observed == i - 1
            observed = i
            if adjacent and fault != "drift" and mode != "observations":
                # Only a displayed prior estimate can have settled by now.
                miss = 0 if previous_hint is None else abs(truth[i] - previous_hint)
                allowed = mode != "guarded" or miss <= 1 / 0.7 - 1 - math.sqrt(0.02)
                if allowed:
                    if fault == "loss" and i % 7 == 0:
                        expired += 1
                    elif mode == "persistence":
                        hint = truth[i]
                    else:
                        hint = 2 * truth[i] - truth[i - 1]
        previous_hint = hint
        held = truth[observed]
        shown = held if hint is None else hint
        # The next capture enters the calculation only for scoring.
        target = truth[i + 1]
        error = abs(target - shown)
        all_errors.append(error)
        if hint is not None:
            hint_errors.append(error)
            paired_errors.append(abs(target - held))

    def average(errors):
        return math.fsum(errors) / len(errors) if errors else None

    return dict(received=received, corrected=corrected, issued=len(hint_errors) + expired, shown=len(hint_errors),
                expired=expired, mae=average(all_errors), hint_mae=average(hint_errors),
                paired_mae=average(paired_errors))


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def finite(token):
    value = float(token)
    if not math.isfinite(value):
        raise ValueError("nonfinite number")
    return value


def verify(path):
    missing = set(product(SYSTEMS, MODES, SEEDS))
    regressions = 0
    with path.open(encoding="utf-8") as stream:
        for number, raw in enumerate(stream, 1):
            row = json.loads(raw, object_pairs_hook=unique, parse_constant=finite, parse_float=finite)
            system, mode, seed = key = row["os"], row["mode"], row["seed"]
            if type(seed) is not int or key not in missing:
                raise ValueError(f"line {number}: unknown or duplicate process {key}")
            missing.remove(key)
            for metric in ("ingest_ns", "assist_ns", "select_ns", "total_ns"):
                v = row[metric]
                if (not isinstance(v, list) or len(v) != 3 or
                        any(type(t) is not int or t < 0 for t in v) or v != sorted(v)):
                    raise ValueError(f"{key}: invalid percentiles")
            if (row["peak_bytes"] <= 0 or row["cpu_s"] < 0 or row["wall_s"] <= 0 or
                    not math.isclose(row["wall_s"] * row["per_s"], 9*N)):
                raise ValueError(f"{key}: invalid process counters")
            cells = set(product(WAVES, FAULTS))
            if not isinstance(row["cells"], list) or len(row["cells"]) != len(cells):
                raise ValueError(f"{key}: expected nine cells")
            for cell in row["cells"]:
                wave, fault = pair = cell["wave"], cell["fault"]
                if pair not in cells:
                    raise ValueError(f"{key}: unknown or duplicate cell {pair}")
                cells.remove(pair)
                expected = score(mode, seed, wave, fault)
                for name, want in expected.items():
                    got = cell[name]
                    if want is None:
                        ok = got is None
                    elif type(want) is int:
                        ok = type(got) is int and got == want
                    else:
                        # Permit decimal rounding and different libm sine reductions.
                        ok = (type(got) in (int, float) and got >= 0 and
                              math.isclose(got, want, rel_tol=1e-9, abs_tol=1e-9))
                    if not ok:
                        raise ValueError(f"{key} {pair} {name}: expected {want}, got {got}")
                if mode == "velocity":
                    baseline = score("observations", seed, wave, fault)["mae"]
                    regressions += int(expected["mae"] > baseline + 1e-9)
    if missing:
        raise ValueError(f"missing processes: {sorted(missing)}")
    # A faithfully recorded regression passes evidence validation but bars promotion.
    print(json.dumps(dict(processes=24, cells=216, decisions_per_cell=N,
                          velocity_regressions=regressions, scores="verified")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    try:
        verify(parser.parse_args().path)
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        raise SystemExit(f"PPC-2 verification failed: {exc}") from None
