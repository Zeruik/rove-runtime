# SPDX-License-Identifier: MIT
"""RFC 003 PPC-4, offline synthetic display only. Run once per platform."""
from collections import deque
import hashlib
import itertools
import json
import math
import random
import statistics
import subprocess
import sys
import time

TRAIN = (101, 103, 107)
CAL = (211, 223, 227)
TEST = (307, 311, 313)
WAVES = ("smooth", "step", "noise")
LINKS = ("clean", "outage", "drift")
POLICIES = ("hold", "velocity", "robust", "selective")
STEP, N = 100000, 400


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def line(row):
    return (json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def trace(seed, wave, link):
    """Only the trace generator and evaluator have access to scenario labels."""
    rng = random.Random(seed)
    for i in range(1, N + 2):
        k = i + seed
        u = rng.uniform(-1, 1)
        x = 21 + math.sin(math.tau * k / 80)
        if wave == "smooth":
            v = x + 0.005 * u
        elif wave == "step":
            v = 21 + 3 * ((k // 31) % 2)
        elif wave == "noise":
            v = 21 + 0.8 * u
        elif wave == "mismatch":
            v = x if i <= 200 else 21 + math.sin(math.tau * k / 9) + 0.15 * u
        else:
            raise ValueError("wave")
        t = i * STEP
        raw = t + (10 * i if link == "drift" else 0)
        yield [i, t, raw, t + 3000, t + 8000, round(v, 6)]


def slope(history):
    if len(history) != 5:
        return None
    delta = [history[j] - history[j - 1] for j in range(1, 5)]
    if (abs(delta[-1]) < 0.01 or max(map(abs, delta)) > 0.15 or
            any(abs(a - b) > 0.04 for a, b in zip(delta, delta[1:]))):
        return None
    return delta[-1]


def windows(seeds):
    # Pool eligible, clean windows before applying the online cooldown rule.
    for seed, wave in itertools.product(seeds, WAVES):
        history = deque(maxlen=5)
        for row in trace(seed, wave, "clean"):
            change = slope(history)
            if change is not None:
                yield history[-1], change, row[-1]
            history.append(row[-1])


def fit():
    require(len(set(TRAIN + CAL + TEST)) == len(TRAIN + CAL + TEST), "seed overlap")
    train = list(windows(TRAIN))
    require(train, "empty fit")

    def loss(c):
        return math.fsum(abs(x + c * d - y) for x, d, y in train) / len(train)

    coefficient = min((0, 0.5, 1), key=lambda c: (loss(c), c))
    errors = sorted(abs(x + coefficient * d - y) for x, d, y in windows(CAL))
    rank = (95 * (len(errors) + 1) + 99) // 100
    width = errors[rank - 1] if rank <= len(errors) else None
    return dict(train_n=len(train), cal_n=len(errors), coefficient=coefficient, width=width)


class Display:
    """Visible readings only. The pending forecast is immutable until settlement."""
    def __init__(self, policy, fit_info):
        self.policy = policy
        self.width = fit_info["width"] if policy == "selective" else None
        self.coefficient = fit_info["coefficient"]
        self.enabled = (fit_info["cal_n"] >= 100 and self.coefficient != 0 and
                        self.width is not None and self.width <= 0.25)
        self.history = deque(maxlen=5)
        self.previous_raw = None
        self.latest = None
        self.pending = None
        self.cooldown = 0
        self.extra = self.measured = self.invalidated = self.misses = self.settled = 0
        self.reconnects = 0

    def estimate(self):
        h = self.history
        if self.policy == "velocity" and len(h) >= 2:
            return h[-1] + (h[-1] - h[-2])
        if self.policy == "robust" and len(h) >= 4:
            return h[-1] + statistics.median(h[j] - h[j - 1] for j in (-3, -2, -1))
        if self.enabled and not self.cooldown:
            change = slope(h)
            if change is not None:
                return h[-1] + self.coefficient * change
        return None

    def settle(self, row):
        if self.pending is None:
            return
        source, target, estimate = self.pending
        self.pending = None
        if row is None:
            self.extra += len(line([source, None, None]))
            self.invalidated += 1
        else:
            require(row[0] == source + 1 and row[1] == target and row[4] < target + 45000,
                    "wrong settlement")
            residual = row[-1] - estimate
            self.extra += len(line([source, row[0], residual]))
            self.settled += 1
            if self.width is not None and abs(residual) > self.width:
                self.cooldown = 5
                self.misses += 1

    def decide(self, row, issue, target):
        if row is not None:
            i, capture, raw, receive, visible, value = row
            require(capture <= receive <= visible <= issue < target, "future input")
        self.settle(row)
        if row is None:
            self.history.clear()
            self.previous_raw = None
        else:
            if self.latest is not None and self.previous_raw is None:
                self.reconnects += 1
            if self.previous_raw is None or raw - self.previous_raw != STEP:
                self.history.clear()
            self.previous_raw = raw
            self.history.append(value)
            self.latest = (capture, value)
            self.measured += len(line([i, capture, value]))
        guess = self.estimate()
        if self.cooldown:
            self.cooldown -= 1
        if guess is not None:
            require(row is not None and target == capture + STEP and math.isfinite(guess),
                    "invalid extrapolation")
            self.extra += len(line([i, issue, target, target + 45000, guess, self.width]))
            self.pending = i, target, guess
            return guess, True
        if self.latest is not None and target - self.latest[0] <= 350000:
            return self.latest[1], False
        return None, False


def average(xs):
    return math.fsum(xs) / len(xs) if xs else None


def evaluate(seed, wave, link, policy, fitted):
    display = Display(policy, fitted)
    archive = bytearray()
    elapsed, errors, hint_errors = [], [], []
    available_mask = 0
    frozen = None
    for row in trace(seed, wave, link):
        archive.extend(line(row))
        i, capture = row[:2]
        # Score the already-frozen decision even if the new input is hidden.
        if frozen is not None:
            value, hinted = frozen
            if value is not None:
                error = abs(value - row[-1])
                errors.append(error)
                if hinted:
                    hint_errors.append(error)
        delivered = None if link == "outage" and 20 <= i % 50 <= 24 else row
        if i == N + 1:
            display.settle(delivered)
            break
        issue, target = capture + 20000, capture + STEP
        start = time.perf_counter_ns()
        frozen = display.decide(delivered, issue, target)
        elapsed.append(time.perf_counter_ns() - start)
        if frozen[0] is not None:
            available_mask |= 1 << (i - 1)
    require(len(elapsed) == N and len(archive.splitlines()) == N + 1 and
            display.pending is None and display.settled + display.invalidated == len(hint_errors),
            "incomplete trace")
    elapsed.sort()
    covered = None
    if policy == "selective":
        covered = sum(error <= fitted["width"] for error in hint_errors)
    return dict(seed=seed, wave=wave, link=link, policy=policy, measurements=N + 1,
                archive_sha256=hashlib.sha256(archive).hexdigest(), archive_bytes=len(archive),
                available=len(errors), held=len(errors) - len(hint_errors), unavailable=N - len(errors),
                hints=len(hint_errors), covered=covered, invalidated=display.invalidated,
                misses=display.misses, reconnects=display.reconnects, mae=average(errors),
                hint_mae=average(hint_errors), max_error=max(errors),
                dashboard_bytes=display.measured, extra_bytes=display.extra,
                latency_ns=[elapsed[(N * p + 99) // 100 - 1] for p in (50, 95, 99)],
                _available_mask=available_mask, **fitted)


def peak():
    if sys.platform == "win32":
        import ctypes as c

        class Counters(c.Structure):
            _fields_ = [("cb", c.c_uint32), ("faults", c.c_uint32),
                        ("high", c.c_size_t), ("rest", c.c_size_t * 7)]

        info = Counters()
        info.cb = c.sizeof(info)
        if not c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1), c.byref(info), info.cb):
            raise OSError("process memory")
        return info.high
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024


def worker(policy):
    fitted = json.load(sys.stdin)
    start = time.process_time_ns()
    rows = [evaluate(seed, wave, link, policy, fitted)
            for seed, wave, link in itertools.product(TEST, WAVES + ("mismatch",), LINKS)]
    cpu = time.process_time_ns() - start
    high = peak()
    for row in rows:
        row.update(process_cpu_ns=cpu, process_peak_bytes=high)
    sys.stdout.buffer.write(line(rows))


def study():
    if sys.platform == "win32":
        system = "windows"
    elif sys.platform == "linux":
        from pathlib import Path
        release = Path("/proc/sys/kernel/osrelease").read_text().lower()
        system = "wsl" if "microsoft" in release else "linux"
    else:
        raise SystemExit("Windows or Linux required")
    fitted = fit()
    batches = []
    for policy in POLICIES:
        command = [sys.executable, "-I", "-B", __file__, "--worker", policy]
        batch = json.loads(subprocess.check_output(command, input=line(fitted), timeout=90))
        require(len(batch) == 36 and all(r["policy"] == policy for r in batch), "worker output")
        batches.append(batch)
    rows = []
    for group in zip(*batches):
        identities = {(r["seed"], r["wave"], r["link"], r["archive_sha256"],
                       r["archive_bytes"], r["dashboard_bytes"]) for r in group}
        require(len(identities) == 1, "acquisition mismatch")
        require(len({r.pop("_available_mask") for r in group}) == 1, "availability mismatch")
        for r in group:
            r["os"] = system
            rows.append(r)
    # Keep every regression for independent promotion-gate review.
    for r in rows:
        sys.stdout.buffer.write(line(r))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        study()
    elif len(sys.argv) == 3 and sys.argv[1] == "--worker" and sys.argv[2] in POLICIES:
        worker(sys.argv[2])
    else:
        raise SystemExit("usage: ppc4.py")
