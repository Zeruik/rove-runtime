# SPDX-License-Identifier: MIT
"""Two bounded local history readers. No network, timers for failure bounds only."""
from queue import Empty, Queue
from threading import Event, Lock, Thread


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


class Gate:
    """At most one request per reader and activation in this fixed example."""
    def __init__(self):
        self.lock = Lock()
        self.epoch = 0
        self.active = False
        self.used = set()

    def activate(self, session, records):
        with self.lock:
            require(not self.active and len(records) == 12, "activation")
            self.epoch += 1
            self.session = session
            self.rows = tuple(records)
            self.active = True
            self.used.clear()

    def grant(self, reader, session):
        with self.lock:
            if self.active and reader in ("A", "B") and session == self.session:
                return reader, self.epoch, session
            return None

    def deactivate(self):
        with self.lock:
            self.active = False
            self.rows = self.session = None

    def read(self, reader, ticket, checkpoint):
        with self.lock:
            if not self.active:
                return "inactive", ()
            if reader not in ("A", "B") or ticket != (reader, self.epoch, self.session):
                return "stale", ()
            if reader in self.used:
                return "duplicate", ()
            self.used.add(reader)
            snapshot = self.rows
        # Immutable scalar tuples only. Work and any blocking happen outside the lock.
        result = tuple(row for row in snapshot)
        checkpoint()
        with self.lock:
            if not self.active or ticket != (reader, self.epoch, self.session):
                return "revoked", ()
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
        if status not in ("history", "revoked"):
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
        if epoch == 2:
            self.pending = [self.delayed.get_nowait() for _ in range(2)]
            self.observe_late(0)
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
