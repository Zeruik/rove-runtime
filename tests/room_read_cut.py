# SPDX-License-Identifier: MIT
"""Two bounded local history readers. No network, timers for failure bounds only."""
from queue import Empty, Queue
from threading import Event, Lock, Thread


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


class Gate:
    """IDs 1..5 per reader per activation. ID 1 preserves the original call."""
    def __init__(self):
        self.lock = Lock()
        self.epoch = 0
        self.active = False
        self.used = {}
        self.versions = {}

    def activate(self, session, records):
        with self.lock:
            require(not self.active and len(records) == 12, "activation")
            self.epoch += 1
            self.session = session
            self.rows = tuple(records)
            self.active = True
            self.used.clear()
            self.versions.clear()

    def grant(self, reader, session):
        with self.lock:
            if self.active and reader in ("A", "B") and session == self.session:
                return reader, self.epoch, session
            return None

    def deactivate(self):
        with self.lock:
            self.active = False
            self.rows = self.session = None

    def _record(self, key, state):
        # Called under the gate lock. Four transitions at most per local request.
        trace = self.versions.setdefault(key, [])
        require(len(trace) < 4, "version bound")
        trace.append((len(trace)+1, state))
        self.used[key] = state

    def request_cancel(self, ticket, operation):
        with self.lock:
            if type(operation) is not int or not self.active:
                return "unavailable"
            key = ticket, operation
            if self.used.get(key) != "pending":
                return "terminal" if key in self.used else "unknown"
            self._record(key, "requested")
            return "requested"

    def cancel(self, ticket, operation):
        with self.lock:
            if not self.active or type(operation) is not int:
                return "unavailable"
            key = ticket, operation
            state = self.used.get(key)
            if state not in ("pending", "requested"):
                return "terminal" if state else "unknown"
            self._record(key, "cancelled")
            return "cancelled"

    def read(self, reader, ticket, checkpoint, operation=1):
        with self.lock:
            if not self.active:
                return "inactive", ()
            if reader not in ("A", "B") or ticket != (reader, self.epoch, self.session):
                return "stale", ()
            if type(operation) is not int or not 1 <= operation <= 5:
                return "invalid", ()
            key = ticket, operation
            if key in self.used:
                return "duplicate", ()
            self._record(key, "pending")
            snapshot = self.rows
        # Immutable scalar tuples only. Work and any blocking happen outside the lock.
        result = tuple(row for row in snapshot)
        checkpoint()
        with self.lock:
            if not self.active or ticket != (reader, self.epoch, self.session):
                return "revoked", ()
            if self.used[key] == "cancelled":
                return "cancelled", ()
            self._record(key, "history")
            return "history", result


class ReceiptBook:
    """One trusted observer. Preserve close-time unknown separately from late evidence."""
    def __init__(self):
        self.open = {}
        self.closed = {}
        self.late = {}

    def activate(self, tickets):
        require(not self.open and len(tickets) == 2, "receipt capacity")
        self.open = {key: "unknown" for key in tickets.values()}

    def close(self):
        require(not self.closed and len(self.open) == 2, "close once")
        self.closed, self.open = self.open, {}

    def accept(self, key, status):
        if status not in ("history", "revoked", "cancelled"):
            return "invalid"
        if key in self.open:
            target, decision = self.open, "current"
        elif key in self.closed:
            target, decision = self.late, "historical"
        else:
            return "unmatched"
        known = target.get(key, self.closed.get(key, "unknown"))
        if known != "unknown":
            return "duplicate" if known == status else "conflict"
        target[key] = status
        return decision


class OperationBook(ReceiptBook):
    """Single trusted observer, four additional IDs in this activation."""
    def __init__(self, ticket, gate):
        self.gate = gate
        super().__init__()
        self.open = {(ticket, i): "unknown" for i in range(2, 6)}

    def accept(self, key, status):
        if not isinstance(key, tuple) or len(key) != 2 or type(key[1]) is not int:
            return "unmatched"
        with self.gate.lock:
            if key not in self.open:
                return "unmatched"
            if self.open[key] == "unknown":
                final = self.gate.used.get(key)
                if final not in ("history", "cancelled"):
                    return "unconfirmed"
                if final != status:
                    return "conflict"
            return super().accept(key, status)


def same_reader(gate, ticket, expected):
    name = ticket[0]
    book = OperationBook(ticket, gate)
    entries = []

    def read(i, cancel=False):
        def checkpoint():
            entries.append(i)
            if cancel:
                require(gate.cancel(ticket, i) == "cancelled", "cancel pending")
        status, rows = gate.read(name, ticket, checkpoint, i)
        require((status, rows) == (("cancelled", ()) if cancel else ("history", expected)),
                "operation result")
        return (ticket, i), status

    first = read(2)
    read(3)  # suppress this receipt only
    cancelled = read(4, True)
    require(book.accept(*cancelled) == "current", "cancel receipt")
    fresh = read(5)
    require(book.accept(*fresh) == "current", "fresh receipt")
    before = list(book.open.values())
    require(before == ["unknown", "unknown", "cancelled", "history"], "premature receipt")
    require(book.accept(*first) == "current", "delayed exact receipt")
    require(book.accept(*first) == "duplicate" and
            book.accept(cancelled[0], "history") == "conflict", "receipt protection")
    for key in (ticket, (ticket, 3.0), (ticket, 6), (("B",)+ticket[1:], 3)):
        require(book.accept(key, "history") == "unmatched", "unissued identity")
    for i in range(2, 6):
        require(gate.read(name, ticket, lambda: entries.append(i), i) == ("duplicate", ()),
                "executed twice")
    require(gate.cancel(ticket, 5) == "terminal" and
            gate.read(name, ticket, lambda: None, 6) == ("invalid", ()), "bounds")
    after = list(book.open.values())
    require(entries == [2,3,4,5] and after == ["history","unknown","cancelled","history"],
            "receipt alias")
    return dict(reader=name, epoch=ticket[1], ids=entries, before=before, after=after,
                rows=[12,12,0,12], duplicateDenied=4, unmatched=4, retry=False)


def cancellation_order(gate, ticket, expected, operation):
    """The reader and local cancellation dispatcher run on distinct threads."""
    key = ticket, operation
    ready, resume = Event(), Event()
    audit, replies = Queue(1), Queue(2)
    lose = operation == 4

    def pause():
        ready.set()
        require(resume.wait(4), "read release timeout")

    def reader():
        status, rows = gate.read(ticket[0], ticket, pause, operation)
        if not lose:
            replies.put_nowait((key, "read", status))
        audit.put_nowait((status, rows))

    def dispatch():
        outcome = gate.cancel(ticket, operation)
        if not lose:
            replies.put_nowait((key, "cancel", outcome))
        return outcome

    worker = Thread(target=reader)
    worker.start()
    try:
        require(ready.wait(4), "no pending read")
        request = gate.request_cancel(ticket, operation)
        require(request == "requested" and replies.empty(), "request is not confirmation")
        if operation == 2:
            decision = dispatch()
        resume.set()
        status, rows = audit.get(timeout=4)
        if operation != 2:
            decision = dispatch()
    finally:
        resume.set()
        worker.join(5)
    require(not worker.is_alive(), "unreclaimed reader")
    cancelled = operation == 2
    require((decision, status, rows) == (("cancelled", "cancelled", ()) if cancelled
            else ("terminal", "history", expected)), "commit boundary")
    with gate.lock:
        trace = list(gate.versions[key])
    require(trace == [(1,"pending"), (2,"requested"), (3,status)], "terminal changed")
    observed = {"read":"unknown", "cancel":"unknown"}
    while not replies.empty():
        identity, channel, value = replies.get_nowait()
        require(identity == key and observed[channel] == "unknown", "wrong receipt")
        observed[channel] = value
    require(observed == ({"read":"unknown", "cancel":"unknown"} if lose else
                         {"read":status, "cancel":decision}), "observer")
    require(gate.read(ticket[0], ticket, lambda: None, operation) == ("duplicate", ()),
            "duplicate read")
    return dict(operation=operation, versions=trace, auditRows=len(rows), decision=decision,
                intent=request, observed=observed, retry=False)


class Trial:
    """One held reader spans the native deactivate callback. Swap roles on reopen."""
    def __init__(self):
        self.gate = Gate()
        self.old = {}
        self.books = [ReceiptBook(), ReceiptBook()]
        self.delayed = Queue(2)
        self.report = []

    def begin(self, session, rows):
        gate = self.gate
        self.expected = tuple(rows)
        epoch = gate.epoch
        require(epoch in (1, 2), "bounded trial")
        self.stale = []
        for name, prior in self.old.items():
            denied = gate.read(name, prior, lambda: None)
            require(denied == ("stale", ()) and gate.grant(name, prior[2]) is None, "old grant")
            self.stale.append(name)
        tickets = {name: gate.grant(name, session) for name in ("A", "B")}
        require(all(tickets.values()), "grant")
        for book in self.books:
            book.activate(tickets)
        self.old = tickets
        self.fast, self.held = ("A", "B") if epoch == 1 else ("B", "A")
        self.release = Event()
        self.ready = {name: Event() for name in tickets}
        self.done = {name: Queue(1) for name in tickets}
        self.acks = Queue(2)

        def run(name):
            def checkpoint():
                self.ready[name].set()
                if name == self.held:
                    require(self.release.wait(12), "release timeout")
                else:
                    require(self.ready[self.held].wait(4), "other reader missing")
            status, data = gate.read(name, tickets[name], checkpoint)
            if name != self.fast or epoch != 2:
                self.acks.put_nowait((tickets[name], status))
                if epoch == 1:
                    self.delayed.put_nowait((tickets[name], status))
            self.done[name].put_nowait((status, data))

        self.workers = [Thread(target=run, args=(n,)) for n in tickets]
        for worker in self.workers:
            worker.start()
        require(self.done[self.fast].get(timeout=5) == ("history", self.expected), "early completion")
        require(self.ready[self.held].is_set() and self.done[self.held].empty(), "held")
        if epoch == 1:
            self.operations = same_reader(gate, tickets[self.fast], self.expected)
        if epoch == 2:
            self.pending = [self.delayed.get_nowait() for _ in range(2)]
            self.observe_late(0)
            self.cancel_orders = [cancellation_order(gate, tickets[self.fast], self.expected, i)
                                  for i in (2,3,4)]
        require(gate.read(self.fast, tickets[self.fast], lambda: None) == ("duplicate", ()), "duplicate")

    def observe_late(self, index):
        book = self.books[index]
        before = dict(book.open)
        outcomes = []
        for key, status in self.pending:
            name, epoch, session = key
            require(session != self.old[name][2] and session[-1] == self.old[name][2][-1],
                    "same archive, separate sessions")
            require(book.accept((name, self.gate.epoch, session), status) == "unmatched"
                    and book.accept((name, epoch, self.old[name][2]), status) == "unmatched"
                    and book.accept((name, epoch), status) == "unmatched", "partial identity")
            require(book.accept(key, status) == "historical", "late association")
            other = "revoked" if status == "history" else "history"
            require(book.accept(key, status) == "duplicate" and book.accept(key, other) == "conflict",
                    "repeat or conflict")
            require(book.closed[key] == "unknown" and book.late[key] == status, "history altered")
            outcomes.append([name, status])
        require(book.open == before, "old receipt changed new request")
        self.report.append(dict(phase=("active", "after_stop")[index], late=outcomes,
                                closeUnknown=len(book.closed), current={k[0]:v for k,v in before.items()},
                                unmatched=6, duplicate=2, conflict=2, retry=False))

    def finish(self):
        require(not self.gate.active, "not deactivated")
        self.release.set()
        for worker in self.workers:
            worker.join(3)
            require(not worker.is_alive(), "reader not reclaimed")
        require(self.done[self.held].get_nowait() == ("revoked", ()), "post-stop leak")
        for name, old in self.old.items():
            require(self.gate.read(name, old, lambda: None) == ("inactive", ()), "inactive admission")
        receipts = {"A": "unknown", "B": "unknown"}
        while True:
            try:
                key, status = self.acks.get_nowait()
                name, epoch, session = key
            except Empty:
                break
            require(epoch == self.gate.epoch and receipts[name] == "unknown", "receipt identity")
            require(key == self.old[name], "session")
            receipts[name] = status
            if epoch == 2:
                for book in self.books:
                    require(book.accept(key, status) == "current", "new receipt")
        if self.gate.epoch == 1:
            for book in self.books:
                book.close()
        else:
            self.observe_late(1)
            require(all({k[0]:v for k,v in b.open.items()} == receipts for b in self.books),
                    "late ordering")
        require(receipts[self.held] == "revoked" and
                receipts[self.fast] == ("history" if self.gate.epoch == 1 else "unknown"), "receipt")
        return dict(epoch=self.gate.epoch, started=2, completed=self.fast, rows=12,
                    revoked=self.held, revokedRows=0, receipts=receipts, inactiveDenied=2,
                    staleDenied=self.stale, joined=2, duplicateDenied=True, retry=False)
