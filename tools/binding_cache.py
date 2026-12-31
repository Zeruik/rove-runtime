# SPDX-License-Identifier: MIT
"""Optional, serial, in-memory reuse of an offline RQB1 token, never its answer."""
from hashlib import sha256
import re
from typing import NamedTuple

from tools import record_window as record

MAX_ID = 2**31-1
MAX_STEP = record.window.MAX
MAX_SLOTS = 8


def _integer(value, low, high=MAX_STEP):
    return type(value) is int and low <= value <= high


def _scope_ok(scope, clock, at_ns):
    # Never store mutable selectors or let True compare equal to epoch 1.
    return (type(scope) is tuple and len(scope) == 4
            and type(clock) is tuple and len(clock) == 3
            and all(type(x) is str and len(x) <= 32 and re.fullmatch("[a-z][a-z0-9-]{0,31}", x)
                    for x in (*scope, clock[0]))
            and scope[3] in record.window.UNITS
            and type(clock[1]) is str and clock[1] in ("ns", "us")
            and _integer(clock[2], 1) and _integer(at_ns, 0, record.window.MAX_ARCHIVE_CUT_NS))


class _Grant(NamedTuple):
    scope: tuple
    clock: tuple
    at_ns: int
    until: int
    binding: str


class _Slot(NamedTuple):
    generation: int = 0
    state: str = "unbound"
    grant: _Grant | None = None


class BindingCache:
    """One trusted session. Serialize calls, advance logical steps and rotate session on restart.

    key = (session, one-based slot, generation). The caller independently supplies
    the expected ID and token digest on every read. No automatic registration.
    """

    def __init__(self, session, capacity=3):
        if not _integer(session, 1, MAX_ID) or not _integer(capacity, 1, MAX_SLOTS):
            raise ValueError("session or capacity")
        self._session = session
        self._slots = [_Slot()] * capacity
        self._now = 0

    @property
    def usage(self):
        """Active slots and logical ASCII token bytes at the last observed step."""
        tokens = [slot.grant.binding for slot in self._slots if slot.grant is not None]
        return len(tokens), sum(map(len, tokens))

    def _advance(self, key, now):
        if (type(key) is not tuple or len(key) != 3
                or not all(_integer(x, 1, MAX_ID) for x in key) or key[1] > len(self._slots)):
            return "key"
        if key[0] != self._session:
            return "session"
        if not _integer(now, self._now):
            return "step"
        self._now = now
        for i, slot in enumerate(self._slots):
            if slot.grant is not None and now >= slot.grant.until:
                self._slots[i] = _Slot(slot.generation, "expired")
        return None

    def bind(self, key, now, until, *, scope, clock, at_ns, record_id, binding_pin, binding):
        """Install metadata only. The exact window and row clocks are checked at read time."""
        problem = self._advance(key, now)
        if problem:
            return problem
        _, pos, gen = key
        slot = self._slots[pos-1]
        if gen <= slot.generation:
            return "generation"
        if slot.grant is not None:
            return "occupied"
        if not _integer(until, now+1):
            return "expiry"
        if any(v is None for v in (scope, clock, at_ns, record_id, binding_pin, binding)):
            return "missing"
        if not _scope_ok(scope, clock, at_ns):
            return "scope"
        match = record.BINDING.fullmatch(binding) if type(binding) is str else None
        if not match:
            return "binding_format"
        if type(binding_pin) is not str or sha256(binding.encode("ascii")).hexdigest() != binding_pin:
            return "binding_digest"
        if type(record_id) is not str or match[1] != record_id:
            return "record_mismatch"
        limit = int(match[2]) * record.MS
        if limit > record.window.MAX:
            return "selection_range"
        if at_ns > limit:
            return "record_cutoff"
        self._slots[pos-1] = _Slot(gen, "hit", _Grant(scope, clock, at_ns, until, binding))
        return "bound"

    def _lookup(self, key, now):
        problem = self._advance(key, now)
        if problem:
            return problem, None
        slot = self._slots[key[1]-1]
        if slot.generation and key[2] != slot.generation:
            return "generation", None
        return slot.state, slot.grant

    def revoke(self, key, now):
        reason, grant = self._lookup(key, now)
        if grant is not None:
            self._slots[key[1]-1] = _Slot(key[2], "revoked")
            return "revoked"
        return "already_revoked" if reason == "revoked" else reason

    def read(self, key, now, data, *, scope=None, clock=None, at_ns=None, origin=None,
             record_id=None, binding_pin=None):
        """Return (lookup diagnosis, original RQB1 handoff). A hit can still be rejected."""
        reason, grant = self._lookup(key, now)
        if grant is not None:
            if any(x is None for x in (scope, clock, at_ns, origin, record_id, binding_pin, data)):
                reason = "missing"
            elif (not _scope_ok(scope, clock, at_ns)
                  or (scope, clock, at_ns) != (grant.scope, grant.clock, grant.at_ns)):
                reason = "scope"
        # On a miss the original record guard stops before opening a projection.
        token = grant.binding if reason == "hit" else None
        return reason, record.receive(data, scope=scope, clock=clock, at_ns=at_ns, origin=origin,
                                      record_id=record_id, binding_pin=binding_pin, binding=token)
