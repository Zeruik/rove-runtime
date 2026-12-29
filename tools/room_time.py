# SPDX-License-Identifier: MIT
"""RCT1 trusted, fixed historical room replay. No external clocks or actions."""
from dataclasses import dataclass
import json
from time import perf_counter_ns

from .room_envelope import Archive, require

MS = 1_000_000
OFFSET = 2 * MS
PERIOD = {1: 10 * MS, 2: 20 * MS}
LAST = {1: 6, 2: 3}


@dataclass(frozen=True)
class Mapping:
    replay: bytes
    generation: int = 1
    offset: int = OFFSET
    error: int = 200_000
    start: int = 0
    stop: int = 60 * MS
    trusted: bool = True

    def project(self, tick):
        if not self.start <= tick < self.stop:
            return None
        return [tick + self.offset - self.error, tick + self.offset + self.error]


class Clock:
    """One replay epoch. Regression latches a fault until the owner is replaced."""
    def __init__(self, archive):
        self.archive = archive
        self.last = -1
        self.fault = False
        self.seen = set()
        self.active = {}

    def display(self, kind, now, *, revoked=False):
        """One-shot simulated lookup, no physical screen expiry guarantee."""
        require(type(kind) is int and kind in PERIOD and type(now) is int
                and now >= 0 and type(revoked) is bool, "display")
        self.fault |= now < self.last
        self.last = now
        hint = self.active.get(kind)
        if revoked or self.fault or hint is None or now >= hint["expiry"]:
            self.active.pop(kind, None)
            return None
        return dict(hint)

    def decide(self, packet, mapping, available, issue, cancelled=False, hints=False):
        r = self.archive.decode(packet)
        require(type(issue) is int and issue >= 0 and type(cancelled) is bool
                and type(hints) is bool, "decision")
        require(available is None or type(available) is int and available >= 0, "available")
        self.fault |= issue < self.last
        self.last = issue
        key = (r.kind, r.sequence)
        event = dict(packet=packet.hex(), readerVisible=available, issue=issue,
                     captureBounds=None, visibleBounds=None, hint=None)

        def stop(reason):
            return dict(event, status=reason)

        if (r.publisher, r.generation) != (1, 1):
            return stop("wrong_owner")
        if key in self.seen:
            return stop("duplicate")
        self.seen.add(key)
        self.active.pop(r.kind, None)
        if cancelled:
            return stop("cancelled_unknown")
        if self.fault:
            return stop("clock_reset")
        if (type(mapping) is not Mapping or mapping.trusted is not True
                or mapping.replay != self.archive.replay or mapping.generation != 1
                or any(type(x) is not int for x in (mapping.error, mapping.offset,
                        mapping.start, mapping.stop, mapping.generation)) or mapping.error < 0):
            return stop("mapping_unknown")
        if available is None or available > issue:
            return stop("visibility_unknown")
        capture = mapping.project(r.capture)
        visible = mapping.project(r.visible)
        event.update(captureBounds=capture, visibleBounds=visible)
        if capture is None or visible is None:
            return stop("outside_mapping")
        if available < visible[0]:
            return stop("inconsistent")
        if issue >= capture[1] + 8 * MS:
            return stop("expired")
        if issue >= capture[0] + 8 * MS:
            return stop("age_uncertain")
        if visible[1] > available:
            return stop("order_uncertain")
        if hints and r.sequence < LAST[r.kind]:
            target = mapping.project(r.capture + PERIOD[r.kind])
            if target is None or target[0] <= issue:
                return stop("target_unknown")
            event["hint"] = dict(model="hold-v1", targetBounds=target,
                                 expiry=r.capture + PERIOD[r.kind] + mapping.offset + 2 * MS,
                                 estimate=r.value, confidence=None)
            self.active[r.kind] = dict(event["hint"])
        return stop("eligible")


def replay(raw, session, scope, *, evidence=False, hints=False):
    """Return the original rows and optional sidecar. All simulation in ns."""
    require(type(evidence) is bool and type(hints) is bool and (not hints or evidence), "opt_in")
    archive = Archive(raw, session, scope)
    rows = []
    if not evidence:
        return list(archive.rows), b""
    clock = Clock(archive)
    mapping = Mapping(archive.replay)
    events = []
    previous = {}
    origin = perf_counter_ns()
    for i, row in enumerate(archive.rows):
        packet = archive.packet(1, 1, i)
        r = archive.decode(packet)
        observed = perf_counter_ns() - origin
        rows.append(row)
        key = (r.kind, r.sequence)
        available = r.visible + OFFSET + 250_000
        cancel = key == (2, 2)
        issue = r.capture + OFFSET + 2 * MS
        event = clock.decide(packet, mapping, None if cancel or available > issue else available,
                             issue, cancel, hints)
        event["readerVisibleAfterReplay"] = None if cancel else available
        event["sourceExpiredAtVisibility"] = r.visible - r.capture >= 8 * MS
        prior = previous.pop(r.kind, None)
        if prior:
            # Settle only after this row is read. A late correction never revives a hint.
            prior["settlement"] = (dict(state="cancelled_unknown") if cancel else
                dict(state="expired_history" if available >= prior["hint"]["expiry"] else "history",
                     sequence=r.sequence, at=available, residual=r.value-prior["hint"]["estimate"]))
        if event["hint"]:
            previous[r.kind] = event
        event["hostRead"] = observed
        events.append(event)
        # A local acknowledgement of classification only, never simulated device work.
        event["hostClassifiedAck"] = (None if cancel or key == (1, 2)
                                      else perf_counter_ns() - origin)
    require(not previous, "unfinished")
    report = dict(schema="RCT1", host="perf_counter_ns_relative", source="sim_ns",
                  reader="reader_sim_ns", mapping=dict(vars(mapping), replay=scope), events=events)
    return rows, (json.dumps(report, sort_keys=True, separators=(",", ":"))+"\n").encode()
