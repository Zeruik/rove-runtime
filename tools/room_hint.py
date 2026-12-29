# SPDX-License-Identifier: MIT
"""RHA1 fixed offline assessment. No runtime subscription or plugin loading."""
import argparse
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parents[1]/"evidence"/"room-pair.jsonl"
PIN = "6427fe375f33aaa4af317f45135704e2f4cef58057d51e45ce9cca5a6130c81c"


@dataclass(frozen=True)
class Budget:
    extra_bytes: int = 2048
    clock_ns: int = 200000
    max_mc: int = 250
    max_mrh: int = 500
    verified_pct: int = 100

    def __post_init__(self):
        for key, value in asdict(self).items():
            if type(value) is not int or not 0 <= value <= (100 if key == "verified_pct" else 10**9):
                raise ValueError("invalid budget")


@dataclass(frozen=True)
class Candidate:
    model: str
    baseline: str
    clock_error_ns: int
    # None means no independent model calibration. Never substitute clock error.
    calibration: str | None


HOLD = Candidate("hold-v1", "last-visible-v1", 200000, None)


@dataclass(frozen=True)
class Window:
    """A source-only decision. No outcome, future value or acknowledgement input."""
    capture: int
    source_visible: int
    reader_visible: int | None
    map_ready: int | None
    issue: int
    target: int
    expiry: int
    cancelled: bool = False

    def check(self, budget):
        times = (self.capture, self.source_visible, self.issue, self.target, self.expiry)
        if any(type(t) is not int or not 0 <= t < 2**63 for t in times):
            return "bad_time"
        if type(self.cancelled) is not bool or self.cancelled:
            return "cancelled"
        if type(self.map_ready) is not int or not 0 <= self.map_ready <= self.issue:
            return "map_unavailable"
        if HOLD.clock_error_ns > budget.clock_ns:
            return "clock_budget"
        if type(self.reader_visible) is not int or self.reader_visible > self.issue:
            return "visibility_unknown"
        if not self.capture <= self.source_visible or self.source_visible+2200000 > self.reader_visible:
            return "order_unknown"
        if self.issue >= self.capture+9800000:
            return "expired_source"
        if not self.issue < self.target-200000 <= self.target+200000 < self.expiry:
            return "target_unknown"
        if self.expiry != self.target+2000000:
            return "bad_expiry"
        return "time_eligible"


def read_cases():
    if SOURCE.resolve() != SOURCE or not SOURCE.is_file():
        raise ValueError("missing fixed source")
    with SOURCE.open("rb") as stream:
        data = stream.read(8193)
    if sha256(data).hexdigest() != PIN:
        raise ValueError("unverified source")
    return [json.loads(line) for line in data.splitlines()]


def window(case, index):
    capture = (0,0,10,20,20,30,40,40,50)[index]*1000000
    visible = capture + (8000000 if index == 5 else 1000000)
    issue = capture+4000000
    seen = visible+2250000
    if seen > issue or index == 4 or (case == "unknown_time" and index == 3):
        seen = None
    return Window(capture, visible, seen, 14000001 if case == "late_map" else 0,
                  issue, capture+(22000000 if index in (1,4) else 12000000),
                  capture+(24000000 if index in (1,4) else 14000000), index == 4)


def persistence(case, index):
    # Independent RCP1 source schedule. No target values enter this comparator.
    tick = window(case, index)
    if tick.check(Budget()) != "time_eligible":
        return None
    humidity = index in (1, 4)
    value = (45000 if humidity else 21000) + tick.capture//(20000000 if humidity else 10000000)*100
    if case == "step" and tick.capture >= 20000000:
        value += 3000 if humidity else 2000
    if case == "noise":
        value += (0,0,350,-250,-500,300,-300,400,250)[index]
    return value


def assess(rows, peak, budget, candidate):
    if candidate != HOLD:
        raise ValueError("unreviewed comparator")
    reasons = []
    if candidate.calibration is None:
        reasons.append("no_calibrated_interval")
    if peak > budget.extra_bytes:
        reasons.append("extra_bytes")
    if candidate.clock_error_ns > budget.clock_ns:
        reasons.append("clock_budget")
    summary = {}
    for kind, unit, limit in ((1,"mC",budget.max_mc),(2,"m%RH",budget.max_mrh)):
        slots = [r for r in rows if r["kind"] == kind]
        issued = [r for r in slots if r["hold"] is not None]
        verified = [r for r in issued if r["status"] == "corrected"]
        worst = max((r["offlineAbs"] for r in issued), default=None)
        error = sum(r["offlineAbs"] for r in issued)
        baseline = sum(abs(r["truth"]-r["baseline"]) for r in issued)
        if worst is None or worst > limit:
            reasons.append(unit+"/error")
        if not verified or len(verified)*100 < len(slots)*budget.verified_pct:
            reasons.append(unit+"/coverage")
        if not issued or error >= baseline:
            reasons.append(unit+"/no_gain")
        summary[unit] = dict(slots=len(slots), issued=len(issued), verified=len(verified),
                             worst=worst, absoluteSum=error, baselineSum=baseline)
    return summary, reasons


def audit(*, model=None, budget=Budget()):
    if model not in (None, HOLD.model) or type(budget) is not Budget:
        raise ValueError("unsupported profile")
    cases = read_cases()
    rows = [dict(r, baseline=persistence(c["case"], r["source"]))
            for c in cases for r in c["scores"]]
    if any((r["baseline"] is None) != (r["hold"] is None) for r in rows):
        raise ValueError("unmatched coverage")
    peak = max(c["optional"]-c["ordinary"] for c in cases)
    summary, reasons = assess(rows, peak, budget, HOLD)
    windows = []
    for c in cases:
        for r in c["scores"]:
            w = window(c["case"], r["source"])
            windows.append(dict(case=c["case"], source=r["source"], status=w.check(budget),
                                **asdict(w)))
    return dict(schema="RHA1", source=PIN, scope="RCP1-offline", candidate=asdict(HOLD),
                requested=model, budget=asdict(budget), peakExtra=peak, quality=summary,
                timeChecks=windows, measured=sum(r["measurement"] is not None for r in rows),
                unknownClassifications=sum(c["unknownAck"] for c in cases),
                processing="unknown", retry=False, selected="ordinary", hintsEmitted=0,
                assessment="disabled" if model is None else "abstain" if reasons else "review_only",
                reasons=reasons)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--model", choices=[HOLD.model])
    parser.add_argument("--summary", action="store_true", help="print a human-readable view instead of JSON")
    for key, default in asdict(Budget()).items():
        parser.add_argument("--"+key.replace("_","-"), type=int, default=default)
    args = vars(parser.parse_args())
    summary = args.pop("summary")
    model = args.pop("model")
    try:
        result = audit(model=model, budget=Budget(**args))
    except (OSError, ValueError):
        print('{"assessment":"unverified","selected":"ordinary","retry":false}', file=sys.stderr)
        return 2
    if summary:
        print("RHA1 / offline / ordinary /", result["assessment"])
        print("Past hold-v1 vs last-visible-v1. No hints emitted. Processing unknown.")
        for unit, q in result["quality"].items():
            print(unit, "verified/slots", f'{q["verified"]}/{q["slots"]}',
                  "worst", q["worst"], "absolute error sums", q["absoluteSum"], q["baselineSum"])
        print("Peak extra stored bytes", result["peakExtra"])
        print("Blocks", ", ".join(result["reasons"]))
    else:
        print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
