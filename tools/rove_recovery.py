# SPDX-License-Identifier: MIT
"""Recorder-owned, opt-in history after a finite callback subscription."""
if __package__:
    from .rove_local import Callbacks, require
else:
    from rove_local import Callbacks, require


class Recoverable(Callbacks):
    """No automatic retries. Only uninvoked rows qualify for history."""
    def __init__(self, hub, key, topic, schema, callback, *, capacity, timeout_ms):
        require(hub._state == "ready" and key not in hub._slots, "fresh_slot_required")
        descriptor = hub._graph.topics.get(topic)
        # Canonical lab RN1: one-digit kind, three int63 fields, signed int32.
        # Budget all topics plus header and seal, not just the selected topic.
        require(descriptor and 88 * sum(t.count for t in hub._graph.topics.values())
                + 81 <= 262144, "history_archive_limit")
        super().__init__(hub, key, topic, schema, callback, capacity=capacity, timeout_ms=timeout_ms)
        self._count = descriptor.count
        self._ledger = bytearray(self._count)
        self._last = 0
        self._sealed = False

    async def __anext__(self):
        e = await super().__anext__()
        if e["event"] == "end":
            require(self._last == self._count == e["through"], "incomplete_ledger")
            self._sealed = True
            return e
        if e["event"] == "gap":
            first, last = e["first"], e["last"]
            code = 1
        else:
            first = last = e["seq"]
            if e["event"] == "expired":
                code = 2
            elif e.get("result") == "quarantined":
                code = 3
            else:
                # Even failed/invalidated callbacks might already have run.
                code = 4
        require(first == self._last + 1 and first <= last <= self._count, "ledger_order")
        self._ledger[first-1:last] = bytes([code]) * (last-first+1)
        self._last = last
        return e

    def recover(self, archive):
        """Explicit, repeatable history query by the recorder after context exit."""
        require(self._sealed and self._closed and not self._busy and
                (self._thread is None or not self._thread.is_alive()), "reader_not_settled")
        reasons = {1: "gap", 2: "expired", 3: "quarantined"}
        hub = self._reader._hub
        rows = hub.history(archive, self._reader._kind, 1, self._count)
        return [dict(row, session=hub.session, reader=self._reader._key, missed=reasons[code])
                for row, code in zip(rows, self._ledger) if code in reasons]
