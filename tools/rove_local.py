# SPDX-License-Identifier: MIT
"""Trusted local source SDK. Graph discovery, bounded fan-out and isolated callbacks."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import inspect
from pathlib import Path
import sys
import threading
from time import perf_counter_ns

if __package__:
    from .rove_graph import Graph, require
    from .rove_fanout import Fanout
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from rove_graph import Graph, require
    from rove_fanout import Fanout


class Callbacks:
    """One blocking synchronous consumer. Use on the recorder loop as an async context."""
    def __init__(self, hub, key, topic, schema, callback, *, capacity, timeout_ms):
        require(type(timeout_ms) is int and 1 <= timeout_ms <= 60000, "callback_budget")
        require(callable(callback) and not inspect.iscoroutinefunction(callback), "sync_callback")
        self._reader = hub.join(key, topic, schema, capacity)
        self._callback = callback
        self._budget = timeout_ms * 1_000_000
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="rove-local")
        self._thread = self._token = self._job = None
        self._busy = self._closed = self._end = False
        self.stop_report = None
        self.unknown_seq = None

    async def __aenter__(self):
        require(not self._closed, "worker_closed")
        return self

    def _invoke(self, event, token, deadline):
        self._thread = threading.current_thread()
        if token.is_set() or self._reader._hub._graph.cancelled or perf_counter_ns() >= deadline:
            return "timeout"
        try:
            result = self._callback(event, token)
            if result is not None:
                if inspect.iscoroutine(result):
                    result.close()
                return "callback_error"
            return "returned"
        except Exception:
            return "callback_error"

    def cancel(self):
        """Loop thread only. Revoke queued work, request cooperative exit."""
        if not self._closed:
            self._closed = True
            if self._token is not None:
                self._token.set()
            if not self._end:
                self.stop_report = self._reader.stop(revoke=True)
            self._pool.shutdown(wait=False)
        return self.stop_report

    async def wait_closed(self, timeout=1.0):
        require(self._closed, "cancel_first")
        deadline = perf_counter_ns() + int(timeout * 1e9)
        while (self._busy or (self._job is not None and not self._job.done())
               or (self._thread is not None and self._thread.is_alive())):
            if perf_counter_ns() >= deadline:
                return False
            await asyncio.sleep(.001)
        return True

    async def __aexit__(self, *_):
        self.cancel()
        if not await self.wait_closed():
            raise TimeoutError("callback still running, retry wait_closed")

    def __aiter__(self):
        return self

    async def __anext__(self):
        if self._end:
            raise StopAsyncIteration
        require(not self._closed and not self._busy, "worker_unavailable")
        self._busy = True
        try:
            e, offered, revision = await self._reader._take()
            if e["event"] == "end":
                self._end = True
            if e["event"] != "observation":
                return e
            if self.unknown_seq is not None:
                del e["row"]
                return dict(e, event="callback", result="quarantined", elapsed_ns=None)
            self.unknown_seq = e["seq"]
            deadline = offered + self._budget
            token = self._reader._interrupt = self._token = threading.Event()
            loop = asyncio.get_running_loop()
            job = self._job = loop.run_in_executor(
                self._pool, self._invoke, deepcopy(e), token, deadline)
            while not job.done():
                remaining = deadline - perf_counter_ns()
                if remaining <= 0:
                    token.set()
                    break
                await asyncio.wait((job,), timeout=remaining / 1e9)
            result = job.result() if job.done() else "timeout"
            elapsed = perf_counter_ns() - offered
            hub = self._reader._hub
            if self._closed:
                result = "cancelled"
            elif elapsed >= self._budget:
                result = "timeout"
            elif (token.is_set() or hub._state != "active" or hub._graph.cancelled
                  or hub._graph.state != "active" or revision != hub._graph.revision):
                result = "invalidated"
            elif result == "returned":
                result = "ok"
            if result not in ("timeout", "cancelled"):
                self.unknown_seq = None
            del e["row"]
            return dict(e, event="callback", result=result, elapsed_ns=elapsed)
        except BaseException:
            self.cancel()
            raise
        finally:
            self._reader._interrupt = None
            self._busy = False
