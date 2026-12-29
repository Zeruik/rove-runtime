# SPDX-License-Identifier: MIT
"""Rove offline reader for trusted local temperature recordings. No live IO."""
import argparse
from dataclasses import asdict, dataclass
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys
import zlib

MAX_NS = 2**63 - 1
MAX_RECORD = 16 + 48 * 100_000
MAX_CONTROL = 72 * 100_000
KINDS = ("", "intent", "notice", "hint", "correction", "invalidate", "close")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def positive_zero(x):
    return x == 0 and math.copysign(1, x) > 0


def checked(data, fmt):
    require(zlib.crc32(data[:-4]) == int.from_bytes(data[-4:], "little"), "crc")
    return struct.unpack(fmt, data[:-4])


@dataclass(frozen=True, slots=True)
class Measurement:
    sequence: int
    capture_ns: int
    celsius: float
    variance: float


def recording(raw):
    """Decode an entire RVR1 v1 archive or raise before exposing any frames."""
    require(type(raw) is bytes and 16 <= len(raw) <= MAX_RECORD, "record_size")
    magic, size, count = checked(raw[:16], "<4sII")
    require((magic, size) == (b"RVR1", 48) and count and len(raw) == 16+48*count,
            "record_header")
    out = []
    for i in range(count):
        j = 16 + i*48
        tag, seq, stamp, value, var = checked(raw[j:j+48], "<12sQQdd")
        require(tag == b"ROVE\x01\0\x01\x00\x30\0\0\0", "frame_header")
        require(seq == i+1 and stamp <= MAX_NS and (not out or stamp >= out[-1].capture_ns),
                "record_order")
        require(-273.15 <= value <= 10000 and 0 <= var <= 1e12, "sample_range")
        out.append(Measurement(seq, stamp, value, var))
    return tuple(out)


@dataclass(frozen=True, slots=True)
class Event:
    kind: str
    reference: int
    at_ns: int
    target_ns: int
    expiry_ns: int
    value: float
    width: float
    flag: int


@dataclass(frozen=True, slots=True)
class Replay:
    events: tuple
    copies: tuple
    application_bytes: int

    def at(self, ns):
        """Historical query only. All events at ns take effect before returning."""
        require(type(ns) is int and 0 <= ns <= MAX_NS, "query_time")
        state, copy, hint = "not_open", None, None
        index = 0
        for event in self.events:
            if event.at_ns > ns:
                break
            if event.kind == "intent":
                state = "no_copy"
            elif event.kind == "notice":
                copy = self.copies[index]
                index += 1
                state = "available"
            elif event.kind == "hint":
                hint = event
            elif event.kind in ("correction", "invalidate"):
                hint = None
            else:
                state = "lease_expired" if event.flag else "cancelled"
                copy = hint = None
        if copy and ns-copy.capture_ns > self.events[0].target_ns:
            state, copy = "stale", None
        if hint and ns >= hint.expiry_ns:
            hint = None
        return state, copy, hint


def ordinary(archive, display):
    """Check ordinary RVF1 copies in order. No implied grant or visibility time."""
    samples = recording(archive)
    require(type(display) is bytes and len(display) % 48 == 0
            and len(display) <= len(archive)-16, "display_size")
    result = []
    last = 0
    for start in range(0, len(display), 48):
        seq = struct.unpack_from("<Q", display, start+12)[0]
        offset = 16+(seq-1)*48
        require(last < seq <= len(samples) and
                display[start:start+48] == archive[offset:offset+48], "ordinary_mismatch")
        result.append(samples[seq-1])
        last = seq
    return tuple(result)


def replay(archive, control, display, *, generation, budget=936, allow_hints=False):
    """Join field 0 temperature notifications to independent RVF1 display copies."""
    require(type(generation) is int and generation > 0 and type(allow_hints) is bool, "grant")
    require(type(budget) is int and 144 <= budget <= MAX_CONTROL, "local_budget")
    require(type(control) is bytes and 144 <= len(control) <= budget and len(control)%72 == 0,
            "control_size")
    require(type(display) is bytes and len(display)%48 == 0 and len(display) <= len(archive),
            "display_size")
    samples = recording(archive)
    events, copies = [], []
    pending = None
    latest = last_notice = last_hint = observed = capture = 0
    for pos in range(0, len(control), 72):
        tag, minor, k, flag, reserved, field, gen, ref, t, target, end, v, w = checked(
            control[pos:pos+72], "<4sBBBBIQQQQQdd")
        require((tag, minor, reserved, field, gen) == (b"RDN1", 0, 0, 0, generation)
                and 1 <= k <= 6 and flag <= 1 and (k in (1,6) or not flag), "event_header")
        require(max(t, target, end) <= MAX_NS and math.isfinite(v) and math.isfinite(w)
                and math.copysign(1, w) > 0, "event_range")
        event = Event(KINDS[k], ref, t, target, end, v, w, flag)
        blank = end == 0 and positive_zero(w)
        if not events:
            require(k == 1 and len(control) <= ref <= budget and target and t < end
                    and math.copysign(1, v) > 0, "intent")
            require((flag and allow_hints and w > 0) or (not flag and not w), "hint_grant")
            intent = event
        elif t < events[-1].at_ns or t > intent.expiry_ns:
            raise ValueError("chronology")
        elif pending:
            require(k in (4,5) and ref == pending.reference and target == pending.target_ns
                    and blank, "settlement")
            if k == 4:
                require(ref < len(samples) and target <= t < pending.expiry_ns, "late_correction")
                actual = samples[ref]
                require(actual.capture_ns == target and actual.celsius-pending.value == v,
                        "correction_mismatch")
                latest = observed = ref+1
                capture = target
            else:
                require(positive_zero(v), "invalidate")
            pending = None
        elif k == 6:
            require(pos+72 == len(control) and not ref and not target and blank
                    and positive_zero(v) and flag == (t == intent.expiry_ns), "close")
        else:
            require(k in (2,3) and t < intent.expiry_ns and 1 <= ref <= len(samples)
                    and ref >= latest, "reference")
            stamp = samples[ref-1].capture_ns
            require(intent.at_ns <= stamp <= t and t-stamp <= intent.target_ns, "source_age")
            if k == 2:
                require(blank and positive_zero(v) and ref > last_notice and target == stamp
                        and (not observed or ref == observed or stamp > capture), "notice")
                offset = 16+(ref-1)*48
                j = len(copies)*48
                require(display[j:j+48] == archive[offset:offset+48], "copy_mismatch")
                copies.append(samples[ref-1])
                last_notice = observed = ref
                capture = stamp
            else:
                require(intent.flag and ref > last_hint and t < target < end <= intent.expiry_ns
                        and target-stamp <= intent.target_ns and w <= intent.width, "hint")
                pending, last_hint = event, ref
            latest = ref
        events.append(event)
    require(events[-1].kind == "close" and not pending, "unfinished")
    require(len(display) == len(copies)*48, "extra_copy")
    return Replay(tuple(events), tuple(copies), len(archive)+len(control)+len(display))


def local(path, limit):
    require(stat.S_ISREG(os.lstat(path).st_mode), "regular_file_required")
    with open(path, "rb", opener=lambda p,f: os.open(
            p, f | getattr(os,"O_NONBLOCK",0) | getattr(os,"O_NOFOLLOW",0))) as src:
        require(stat.S_ISREG(os.fstat(src.fileno()).st_mode), "regular_file_required")
        data = src.read(limit+1)
    require(len(data) <= limit, "file_limit")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--events", type=Path)
    parser.add_argument("--display", type=Path)
    parser.add_argument("--generation", type=int)
    parser.add_argument("--at-ns", type=int)
    parser.add_argument("--allow-hints", action="store_true")
    parser.add_argument("--budget", type=int, default=936)
    args = parser.parse_args()
    try:
        raw = local(args.archive, MAX_RECORD)
        if args.events:
            require(args.display and args.at_ns is not None, "provide_display_and_time")
            result = replay(raw, local(args.events, MAX_CONTROL), local(args.display, MAX_RECORD),
                            generation=args.generation, budget=args.budget, allow_hints=args.allow_hints)
            state, copy, hint = result.at(args.at_ns)
            output = dict(mode="historical", state=state, copy=asdict(copy) if copy else None,
                          hint=asdict(hint) if hint else None, application_bytes=result.application_bytes)
        else:
            require(not args.display and args.at_ns is None and args.generation is None
                    and not args.allow_hints, "provide_events")
            samples = recording(raw)
            output = dict(mode="archive", count=len(samples), last=asdict(samples[-1]),
                          application_bytes=len(raw))
        print(json.dumps(output, allow_nan=False))
    except (ValueError, OSError) as exc:
        parser.error(str(exc) if isinstance(exc, ValueError) else "local_io")


if __name__ == "__main__":
    main()
