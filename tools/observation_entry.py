# SPDX-License-Identifier: MIT
"""Local observation API v1. Only explicit isolate() creates callback workers."""
import asyncio
from pathlib import Path
from .rove_graph import Graph, require, rn
from .rove_fanout import Fanout
from .rove_recovery import Recoverable

API_VERSION = 1
__all__ = ["API_VERSION", "Session", "history"]


def history(path, *, expected_sha256=None):
    """Verify complete RN1 framing and digest before disclosing any history."""
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "regular_archive_required")
    with path.open("rb") as stream:
        data = stream.read(262145)
    require(len(data) <= 262144, "history_size_limit")
    rows = list(rn.history(iter(data.splitlines(keepends=True))))
    if expected_sha256 is not None:
        require(data.splitlines()[-1][4:].decode("ascii") == expected_sha256, "receipt_mismatch")
    return rows


class Session:
    """A single trusted local producer. One loop owns every reader."""
    def __init__(self, producer):
        self._graph = Graph(producer)
        self._source = self._hub = None
        self._open = False

    async def __aenter__(self):
        await self._graph.__aenter__()
        self._hub = Fanout(self._graph)
        self._open = True
        return self

    @property
    def topics(self):
        require(self._open, "session_not_open")
        return self._graph.topics

    def subscribe(self, key, topic, schema, *, capacity=4):
        require(self._open, "session_not_open")
        return self._hub.join(key, topic, schema, capacity)

    def isolate(self, key, topic, schema, callback, *, capacity, timeout_ms):
        """Use the returned object inside its own async with block."""
        require(self._open, "session_not_open")
        return Recoverable(self._hub, key, topic, schema, callback,
                           capacity=capacity, timeout_ms=timeout_ms)

    def start(self, archive):
        require(self._open, "session_not_open")
        self._source = self._hub.start(archive)

    async def finish(self):
        require(self._source is not None, "start_first")
        return await asyncio.shield(self._source)

    async def __aexit__(self, typ, value, tb):
        self._open = False
        try:
            if self._source is None:
                self._hub._transition("unknown")
            else:
                if not self._source.done():
                    self._source.cancel()
                outcome, = await asyncio.gather(self._source, return_exceptions=True)
                if (typ is None or (typ is ValueError and str(value) == "source_incomplete")) and isinstance(outcome, BaseException):
                    if isinstance(outcome, asyncio.CancelledError):
                        raise ValueError("session_incomplete")
                    raise outcome
        finally:
            await self._graph.close()
