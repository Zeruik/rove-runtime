# SPDX-License-Identifier: MIT
"""RDR1. Optional post-run reconciliation for trusted, initial RFM1 readers."""
from hashlib import sha256
import json
from .rove_node import history, Intent


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def same(a, b):
    def canonical(x):
        return json.dumps(x, sort_keys=True, allow_nan=False, separators=(",", ":"))
    return canonical(a) == canonical(b)


def report(raw, body_sha, session, reader, kind, events):
    """Supply the expected binding separately. No implicit replay or retry."""
    check(type(raw) is bytes and len(raw) <= 262144, "archive_size")
    check(type(session) is str and len(session) == 32 and
          all(c in "0123456789abcdef" for c in session), "session")
    check(type(reader) is str and reader.isidentifier() and len(reader) <= 48, "reader")
    check(type(kind) is int and kind in (1, 2), "kind")
    archive = list(history(raw.splitlines(keepends=True)))
    check(raw.splitlines()[-1][4:].decode() == body_sha, "body_receipt")
    rows = {r["seq"]:r for r in archive if r["kind"] == kind}
    check(rows and type(events) is list and len(events) <= 2*len(rows)+1, "report_size")
    binding = dict(schema="RFM1", session=session, reader=reader, generation=1, kind=kind)
    receipt = dict(binding, schema="RDR1")
    facts = {n:dict(recorded=True, delivery="unknown", processing="unknown", history=False)
             for n in rows}
    cursor = at = last_ns = 0
    terminal = pending = None
    gaps = []
    for packet in events:
        check(type(packet) is list and len(packet) == 2, "packet")
        ns, e = packet
        check(type(ns) is int and last_ns <= ns < 2**63 and type(e) is dict, "local_clock")
        last_ns = ns
        op = e.get("event")
        if op == "history":
            seq = e.get("seq")
            check(terminal == "end" and type(seq) is int and seq in rows
                  and facts[seq]["delivery"] in ("gap", "expired") and not facts[seq]["history"]
                  and same(e, dict(receipt, event=op, seq=seq, row=rows[seq])), "history_ineligible")
            facts[seq].update(history=True, history_ns=ns)
            continue
        check(terminal is None, "already_closed")
        if op == "processed":
            check(pending is not None and same(e, dict(receipt, event=op, seq=pending)), "unmatched_ack")
            facts[pending].update(processing="confirmed", ack_ns=ns)
            pending = None
            continue
        pending = None  # Later reads cannot confirm an earlier unacknowledged handoff.
        now = e.get("at")
        check(type(now) is int and at <= now < 2**63, "sim_clock")
        at = now
        base = dict(binding, event=op, at=at)
        if op == "end":
            check(cursor == len(rows) and at >= archive[-1]["visible"]
                  and same(e, dict(base, through=cursor, sha256=body_sha)), "bad_end")
            terminal = op
            continue
        if op == "revoked":
            check(same(e, dict(base, cursor=cursor, through=cursor, missing={})), "unclear_revocation")
            terminal = op
            continue
        check(cursor < len(rows), "extra_event")
        first = cursor+1
        if op == "gap":
            last, causes = e.get("last"), e.get("causes")
            check(type(last) is int and first <= last <= len(rows) and rows[last]["visible"] <= at
                  and type(causes) is dict and set(causes) <= {"overflow","paused","closed"}
                  and all(type(v) is int and v > 0 for v in causes.values())
                  and sum(causes.values()) == last-first+1
                  and same(e, dict(base, first=first, last=last, causes=causes)), "invalid_gap")
            gaps.append(dict(first=first, last=last, causes=causes.copy()))
            for seq in range(first, last+1):
                facts[seq].update(delivery="gap", processing="not_invoked", report_ns=ns, at=at)
            cursor = last
            continue
        cursor = first
        r = rows[cursor]
        check(at >= r["visible"], "before_visibility")
        reason = ("source_late" if r["visible"]-r["capture"] >= Intent().age else
                  "queue_age" if at-r["capture"] >= Intent().age else None)
        if reason:
            check(same(e, dict(base, event="expired", seq=cursor, reason=reason)), "expiry")
            facts[cursor].update(delivery="expired", reason=reason, processing="not_invoked",
                                 report_ns=ns, at=at)
        else:
            expected = dict(r, event="measurement", at=r["visible"])
            check(same(e, dict(base, event="observation", seq=cursor, row=expected)), "handoff")
            facts[cursor].update(delivery="delivered", receive_ns=ns, at=at)
            pending = cursor
    return dict(schema="RDR1", body=body_sha, file=sha256(raw).hexdigest(),
                binding=binding, terminal=terminal or "unsealed", gaps=gaps, facts=facts)
