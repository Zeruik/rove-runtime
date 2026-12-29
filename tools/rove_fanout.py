# SPDX-License-Identifier: MIT
"""RFM1 trusted local fan-out over a configured RGD1 graph. One asyncio loop."""
import asyncio
from collections import Counter, deque
from pathlib import Path
from time import perf_counter_ns
import sys
from uuid import uuid4

if __package__:
    from .rove_graph import require, rn
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from rove_graph import require, rn


class Reader:
    """Single waiter. A returned sequence means handed out, not processed."""
    def __init__(self, owner, key, kind, capacity, previous):
        self._hub, self._key, self._kind = owner, key, kind
        self._queue = deque(maxlen=capacity)
        self._ready = asyncio.Event()
        self._interrupt = None
        self._waiting = self._done = False
        self._generation = previous._generation + 1 if previous else 1
        self._cursor = previous._cursor if previous else owner._seen[kind]
        self._loss = previous._loss.copy() if previous else Counter()
        if previous:
            self._loss["offline"] += owner._seen[kind] - previous._stopped
        self._status = "attached"

    def _clear(self, reason):
        if self._interrupt is not None:
            self._interrupt.set()
        if self._queue:
            self._loss[reason] += len(self._queue)
            self._queue.clear()
        self._ready.set()

    def _offer(self, row):
        if len(self._queue) == self._queue.maxlen:
            self._loss["overflow"] += 1
        self._queue.append((row, perf_counter_ns(), self._hub._graph.revision))
        self._ready.set()

    def _event(self, event, **fields):
        return dict(schema="RFM1", session=self._hub.session, reader=self._key,
                    generation=self._generation, kind=self._kind, event=event,
                    at=self._hub._now, **fields)

    def stop(self, *, revoke=False):
        require(self._status == "attached" and not self._done, "inactive_reader")
        self._status = "revoked" if revoke else "detached"
        self._stopped = self._hub._seen[self._kind]
        self._clear(self._status)
        return self._event(self._status, cursor=self._cursor, through=self._stopped,
                           missing=dict(+self._loss))

    async def read(self):
        return (await self._take())[0]

    async def read_timed(self, timeout_ms):
        """Check host age at handoff. Does not impose an idle wait timeout."""
        require(type(timeout_ms) is int and 1 <= timeout_ms <= 60000, "reader_budget")
        event, offered, _ = await self._take()
        if offered is not None:
            elapsed = perf_counter_ns() - offered
            if event["event"] == "observation" and elapsed >= timeout_ms * 1_000_000:
                del event["row"]
                event.update(event="expired", reason="timeout")
            event["elapsed_ns"] = elapsed
        return event

    async def _take(self):
        require(not self._waiting, "concurrent_read")
        self._waiting = True
        try:
            while True:
                require(self._status == "attached", self._status)
                require(not self._done, "reader_finished")
                hub = self._hub
                require(hub._state != "unknown" and not hub._graph.cancelled, "source_incomplete")
                if +self._loss:
                    first = self._cursor + 1
                    self._cursor += sum(self._loss.values())
                    causes = dict(+self._loss)
                    self._loss.clear()
                    return self._event("gap", first=first, last=self._cursor, causes=causes), None, None
                if self._queue:
                    row, offered, revision = self._queue.popleft()
                    require(row["seq"] == self._cursor + 1, "reader_discontinuity")
                    self._cursor = row["seq"]
                    reason = ("source_late" if row["event"] == "late" else
                              "queue_age" if hub._now - row["capture"] >= rn.Intent().age
                              else None)
                    if reason:
                        return self._event("expired", seq=self._cursor, reason=reason), offered, revision
                    return self._event("observation", seq=self._cursor, row=row.copy()), offered, revision
                if hub._state == "complete":
                    require(self._cursor == hub._seen[self._kind], "missing_tail")
                    self._done = True
                    return self._event("end", through=self._cursor, sha256=hub._digest), None, None
                self._ready.clear()
                await self._ready.wait()
        finally:
            self._waiting = False


class Fanout:
    """One recorder per session. Up to 16 named slots, pinned to one schema each."""
    def __init__(self, graph):
        require(graph.state == "configured" and not graph.used and not graph._fanout, "configure_first")
        self._owner = graph._fanout = object()
        self.session = uuid4().hex
        self._graph = graph
        self._seen = {t.kind: 0 for t in graph.topics.values()}
        self._slots = {}
        self._now = 0
        self._state = "ready"
        self._digest = None

    def join(self, key, name, schema, capacity=4):
        require(self._state in ("ready", "starting", "active", "paused"), "session_ended")
        require(type(key) is str and 0 < len(key) <= 48 and key.isidentifier(), "reader_id")
        require(type(capacity) is int and 1 <= capacity <= 64, "capacity")
        topic = self._graph.topics.get(name)
        require(topic and topic.schema == schema, "topic_schema")
        old = self._slots.get(key)
        require(old or len(self._slots) < 16, "no_slots")
        require(not old or (old._status == "detached" and old._kind == topic.kind),
                "slot_unavailable")
        reader = Reader(self, key, topic.kind, capacity, old)
        self._slots[key] = reader
        return reader

    def _transition(self, state):
        self._state = state
        for reader in self._slots.values():
            if reader._status == "attached":
                reader._clear(state)

    def start(self, archive):
        """Schedule once. Wake readers even if cancelled before first dispatch."""
        require(self._state == "ready", "single_session")
        self._state = "starting"
        task = asyncio.create_task(self._run(archive))
        task.add_done_callback(self._finished)
        return task

    def _finished(self, task):
        if task.cancelled() and self._state == "starting":
            self._transition("unknown")

    async def _run(self, archive):
        stream = None
        try:
            requests = {t.name: (t.schema, rn.Intent()) for t in self._graph.topics.values()}
            stream = self._graph.subscribe(requests, archive, _owner=self._owner)
            async for e in stream:
                if e["event"] == "receipt":
                    require(self._state == "closed" and e["counts"] == self._seen,
                            "bad_completion")
                    self._digest = e["sha256"]
                    self._transition("complete")
                    return e
                self._now = e["at"]
                if e["event"] == "state":
                    self._transition(e["state"])
                else:
                    require(e["event"] in ("measurement", "late"), "unexpected_side_channel")
                    k = e["kind"]
                    self._seen[k] = e["seq"]
                    for reader in self._slots.values():
                        if reader._kind == k and reader._status == "attached":
                            reader._offer(e)
                await asyncio.sleep(0)  # give runnable consumers a turn, never await their work
            raise ValueError("missing_receipt")
        finally:
            if self._state != "complete":
                self._transition("unknown")
            if stream is not None:
                await stream.aclose()

    def history(self, archive, kind, first, last):
        """Recorder-only, explicit full verification for small trusted lab archives."""
        require(self._state == "complete", "not_verified")
        require(all(type(x) is int for x in (kind, first, last)) and kind in self._seen
                and 1 <= first <= last <= self._seen[kind], "history_range")
        path = Path(archive)
        require(path.is_file() and not path.is_symlink(), "archive_file")
        with path.open("rb") as stream:
            data = stream.read(262145)
        require(len(data) <= 262144, "history_size_limit")
        require(data.endswith(b"END " + self._digest.encode() + b"\n"),
                "archive_identity")
        rows = [r for r in rn.history(iter(data.splitlines(keepends=True)))
                if r["kind"] == kind and first <= r["seq"] <= last]
        require([r["seq"] for r in rows] == list(range(first, last + 1)), "history_gap")
        return rows
