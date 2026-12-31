# SPDX-License-Identifier: MIT
"""Optional record-specific guard for one trusted, offline reader projection."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import reader_window as window
from tools.rove_node import MS

REPORT = "rove.record-references/1"
BINDING = re.compile(r"RQB1:([a-z][a-z0-9-]{0,31}):sim-ms:(0|[1-9][0-9]{0,9}):([0-9a-f]{64})")


def _stop(state, reason):
    return window.Handoff(dict(schema=REPORT, state=state, reason=reason,
                               current=False, downstream_delivery_ns=None, retry=False), None)


def receive(data, *, scope, clock, origin, at_ns=None, record_id=None, binding=None,
            binding_pin=None):
    """Check a separately retained RQB1 selection before building even an empty answer.

    The trusted verifier supplies the expected record_id and binding_pin separately.
    The token commits to one source query and one exact window. No file lookup,
    clock conversion between epochs or inference about absent rows is performed.
    """
    if data is None or (type(data) is bytes and not data):
        return _stop("unknown", "missing_window")
    if any(v is None for v in (record_id, binding, binding_pin)):
        return _stop("unknown", "missing_record_evidence")
    if any(v is None for v in (scope, clock, origin, at_ns)):
        return _stop("unknown", "missing_selection")

    match = BINDING.fullmatch(binding) if type(binding) is str else None
    if not match:
        return _stop("rejected", "binding_format")
    if type(binding_pin) is not str or sha256(binding.encode("ascii")).hexdigest() != binding_pin:
        return _stop("rejected", "binding_digest")
    name, ms, window_pin = match.groups()
    if type(record_id) is not str or name != record_id:
        return _stop("rejected", "record_mismatch")
    query = int(ms)
    if query > window.MAX // MS:
        return _stop("rejected", "selection_range")
    if type(at_ns) is not int or not 0 <= at_ns <= window.MAX:
        return _stop("rejected", "integer_range")
    if at_ns > window.MAX_ARCHIVE_CUT_NS:
        return _stop("rejected", "archive_cutoff")
    if at_ns > query * MS:
        return _stop("rejected", "record_cutoff")

    # The original receiver also requires the embedded cut to match at_ns exactly.
    report, index = window.receive(data, scope=scope, clock=clock, origin=origin,
                                   at_ns=at_ns, pin=window_pin)
    result = dict(report, schema=REPORT)
    if report["state"] in ("history", "empty"):
        result["record"] = dict(id=name, selection_at_ms=query, binding_sha256=binding_pin)
    return window.Handoff(result, index)


def main():
    p = argparse.ArgumentParser(allow_abbrev=False,
                                description="Check one record's window on stdin / 从标准输入按记录核对窗口")
    p.add_argument("--scope", required=True, nargs=4, metavar=("GROUP", "SESSION", "READER", "SOURCE"))
    p.add_argument("--clock", required=True, nargs=3, metavar=("NAME", "UNIT", "EPOCH"))
    p.add_argument("--local", required=True, nargs=3, type=window._decimal,
                   metavar=("SOURCE", "CLOCK", "EPOCH"))
    p.add_argument("--at-ns", type=window._decimal, help="exact cut / 精确截止时刻")
    p.add_argument("--record", help="independently selected ID / 独立选择的记录编号")
    p.add_argument("--binding", help="RQB1:ID:sim-ms:MS:WINDOW_SHA256")
    p.add_argument("--binding-sha256", help="separately retained token digest / 另存的选择串摘要")
    a = p.parse_args()
    try:
        clock = (a.clock[0], a.clock[1], window._decimal(a.clock[2]))
    except argparse.ArgumentTypeError as exc:
        p.error(str(exc))
    answer = receive(sys.stdin.buffer.read(window.LIMIT+1), scope=tuple(a.scope), clock=clock,
                     origin=tuple(a.local), at_ns=a.at_ns, record_id=a.record,
                     binding=a.binding, binding_pin=a.binding_sha256)
    sys.stdout.buffer.write(window._bytes(answer.report))
    return {"history": 0, "empty": 0, "unknown": 3, "rejected": 2}[answer.report["state"]]


if __name__ == "__main__":
    sys.exit(main())
