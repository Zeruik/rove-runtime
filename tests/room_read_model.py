# SPDX-License-Identifier: MIT
"""Bounded reference semantics versus the local history gate, no ROS imports."""
from itertools import product
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from room_read_cut import Gate, OperationBook

EVENTS = ("history2", "cancelled2", "read2", "read3", "cancel2", "request2",
          "history3", "reopen", "old2", "drop")
DEPTH = 4


def step(state, event):
    # Immutable oracle. Each read event includes its indicated checkpoint action.
    generation, finals, known = state
    if event == "reopen":
        return 2, ("idle", "idle"), ("unknown", "unknown")
    if event in ("old2", "drop"):
        return state
    op = int(event[-1])-2
    verb = event[:-1]
    if verb in ("read", "cancel", "request") and finals[op] == "idle":
        outcome = "cancelled" if verb == "cancel" else "history"
        finals = finals[:op]+(outcome,)+finals[op+1:]
    elif verb == finals[op]:
        known = known[:op]+(verb,)+known[op+1:]
    return generation, finals, known


def run(events, sessions, rows):
    gate = Gate()
    original = tuple(rows)
    state = (1, ("idle", "idle"), ("unknown", "unknown"))
    gate.activate(sessions[0], rows)
    ticket = gate.grant("A", sessions[0])
    old = None
    book = OperationBook(ticket, gate)
    entries = []
    for position, event in enumerate(events):
        state = step(state, event)
        if event == "reopen":
            old = ticket
            gate.deactivate()
            gate.activate(sessions[1], rows)
            ticket = gate.grant("A", sessions[1])
            book = OperationBook(ticket, gate)
            entries.clear()
        elif event == "old2":
            book.accept((old, 2), "history")
        elif event != "drop":
            op, verb = int(event[-1]), event[:-1]
            if verb in ("history", "cancelled"):
                book.accept((ticket, op), verb)
            else:
                def checkpoint():
                    entries.append(op)
                    if verb in ("request", "cancel"):
                        gate.request_cancel(ticket, op)
                    if verb == "cancel":
                        gate.cancel(ticket, op)
                duplicate = op in entries
                result, data = gate.read("A", ticket, checkpoint, op)
                want = "duplicate" if duplicate else state[1][op-2]
                if result != want or data != (original if want == "history" else ()):
                    raise ValueError((events, result, want))
        keys = [(ticket, i) for i in (2, 3)]
        actual = (gate.epoch, tuple(gate.used.get(k,"idle") for k in keys),
                  tuple(book.open[k] for k in keys))
        if actual != state or len(entries) != sum(v != "idle" for v in state[1]) or tuple(rows) != original:
            raise ValueError(dict(events=events[:position+1], expected=state, actual=actual))


def verify(sessions, rows, platform=None):
    count = 0
    failures = {}
    for n in range(1, DEPTH+1):
        for events in product(EVENTS, repeat=n):
            if events.count("reopen") > 1 or ("old2" in events and
                    "reopen" not in events[:events.index("old2")]):
                continue
            count += 1
            try:
                run(events, sessions, rows)
            except ValueError as exc:
                failures.setdefault(str(exc.args[0]["events"][-1]) if isinstance(exc.args[0], dict) else "result", exc.args[0])
    summary = dict(platform=platform or sys.platform, depth=DEPTH, sequences=count, shortestByLastEvent=failures)
    print("RoomModel "+json.dumps(summary,separators=(",",":")),flush=True)
    if failures:
        raise RuntimeError("model disagreement")


if __name__ == "__main__":
    verify(("one","two"), [(k,i,21000 if k==1 else 51000) for i in range(1,7) for k in (1,2)])
