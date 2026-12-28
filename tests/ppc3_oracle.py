# SPDX-License-Identifier: MIT
"""Reconstruct RFC 002 scores from the preregistered inputs alone (stdlib)."""
import argparse
from functools import lru_cache
import itertools
import json
import math
from pathlib import Path
import random
import re

PLATFORMS = ("windows", "wsl")
SEEDS = (17, 71)
WAVES = ("smooth", "step", "noise")
FAULTS = ("clean", "drift", "outage")
POLICIES = ("periodic", "delta", "area", "predictive", "adaptive")
TOL = (0.25, 1.5)
N = 600
PERIOD = 100000


def require(ok, message):
    if not ok:
        raise ValueError(message)


@lru_cache(maxsize=6)
def observations(seed, wave):
    rng = random.Random(seed)
    result = [None]  # one-based observation numbers
    for i in range(1, N + 2):
        k = i + seed
        if wave == "smooth":
            pair = 21 + math.sin(math.tau * k / 50), 48 + 4 * math.cos(math.tau * k / 75)
        elif wave == "step":
            pair = (24, 40) if (k // 23) % 2 else (21, 48)
        else:
            pair = 21 + rng.uniform(-0.8, 0.8), 48 + rng.uniform(-3, 3)
        result.append(tuple(round(x, 5) for x in pair))
    return result


def distance(x, y):
    return tuple(abs(a - b) for a, b in zip(x, y))


def inside(error):
    return all(d <= limit for d, limit in zip(error, TOL))


def means(errors):
    if not errors:
        return None
    return [math.fsum(axis) / len(errors) for axis in zip(*errors.values())]


@lru_cache(maxsize=90)
def oracle(seed, wave, fault, policy):
    """Return score fields plus absolute errors keyed by target observation number."""
    values = observations(seed, wave)
    predict = policy in ("predictive", "adaptive")
    shown, estimates = {}, {}
    notices = 0
    last_notice = None
    area = [0.0, 0.0]
    resume = 1
    prior = None
    pending = None
    for i in range(1, N + 1):
        target = i + 1
        # Capture+8 ms precedes issue+delivery at capture+21 ms. Even
        # during an outage, a previous decision has already been scored.
        linked = not (fault == "outage" and 10 <= i % 40 <= 14)
        forecast = None
        if linked:
            current = values[i]
            missed = pending is not None and not inside(distance(current, pending))
            if missed and policy == "adaptive":
                resume = i + 5  # i through i+4 inclusive
            refresh = prior is None or policy == "periodic" or missed
            if prior is not None:
                sent = values[last_notice]
                refresh |= i - last_notice >= 3
                if policy == "area":
                    for j, limit in enumerate(TOL):
                        area[j] += ((prior[j] - sent[j]) + (current[j] - sent[j])) * 0.05
                        refresh |= abs(area[j]) > 0.15 * limit
                else:
                    refresh |= not inside(distance(current, sent))
            if refresh:
                last_notice = i
                notices += 1
                area = [0.0, 0.0]
            # Consecutive visible pairs are sufficient only on the exact
            # source clock. Normalized times cannot repair the raw cadence.
            if predict and prior is not None and fault != "drift" and i >= resume:
                forecast = tuple(x + (x - old) for x, old in zip(current, prior))
            prior = current
        else:
            area = [0.0, 0.0]
            prior = None
        pending = forecast
        if forecast is None:
            if last_notice is None or (target - last_notice) * PERIOD > 350000:
                continue
            display = values[last_notice]
        else:
            display = forecast
        # No target truth feeds the next decision unless actually received.
        shown[target] = distance(display, values[target])
        if forecast is not None:
            estimates[target] = shown[target]

    # Observation 601 can settle a hint but cannot cause a new notice.
    stats = dict(measurements=N + 1, available=len(shown), hints=len(estimates),
                 notices=notices, covered=sum(map(inside, estimates.values())),
                 mae=means(shown), hint_mae=means(estimates))
    return stats, shown, estimates


@lru_cache(maxsize=18)
def common_targets(seed, wave, fault):
    # Use target identities, not just equal counts or common prefix lengths.
    sets = [set(oracle(seed, wave, fault, mode)[1]) for mode in POLICIES]
    return sorted(set.intersection(*sets))


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def number(token):
    x = float(token)
    require(math.isfinite(x), "nonfinite number")
    return x


def same(got, wanted):
    if wanted is None:
        return got is None
    if type(wanted) is int:
        return type(got) is int and got == wanted
    return (isinstance(got, list) and len(got) == 2 and
            all(type(a) in (int, float) and a >= 0 and
                math.isclose(a, b, abs_tol=1e-9, rel_tol=1e-9)
                for a, b in zip(got, wanted)))


def verify(path, details):
    missing = set(itertools.product(PLATFORMS, SEEDS, WAVES, FAULTS, POLICIES))
    groups = {}
    totals = dict(available=0, hints=0, notices=0, covered=0)
    count = 0
    with path.open(encoding="utf-8") as stream:
        for idx, line in enumerate(stream, 1):
            row = json.loads(line, object_pairs_hook=unique, parse_constant=number,
                             parse_float=number)
            key = tuple(row[name] for name in ("os", "seed", "wave", "fault", "policy"))
            system, seed, wave, fault, policy = key
            require(type(seed) is int and key in missing, f"row {idx}: duplicate or unknown cell {key}")
            missing.remove(key)
            digest = row["archive_sha256"]
            require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest),
                    f"{key}: malformed digest")
            require(groups.setdefault((seed, wave, fault), digest) == digest,
                    f"{key}: archive mismatch across policies or platforms")
            expected, valid, hints = oracle(seed, wave, fault, policy)
            common = common_targets(seed, wave, fault)
            expected = dict(expected, common_mae=means({t: valid[t] for t in common}))
            for name, value in expected.items():
                if not same(row[name], value):
                    raise ValueError(f"{key} {name}: expected {value}, got {row[name]}")
            count += 1
            for field in totals:
                totals[field] += expected[field]
            if details:
                print(json.dumps(dict(cell=key, scores=expected, available_targets=list(valid),
                                      hint_targets=list(hints), common_targets=common), separators=(",", ":")))
    require(not missing, f"missing {len(missing)} cells: {sorted(missing)[:3]}")
    # Digest comparison tests consistency only, not replay or authenticity.
    print(json.dumps(dict(scores="verified", cells=count, decisions=count*N,
                          archive_groups=len(groups), **totals), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--details", action="store_true", help="emit target numbers per cell")
    args = parser.parse_args()
    try:
        verify(args.path, args.details)
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
        raise SystemExit(f"PPC-3 verification failed: {exc}") from None
