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


class Trial:
    """One held reader spans the native deactivate callback. Swap roles on reopen."""
    def __init__(self):
        self.gate = Gate()
        self.old = {}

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
                self.acks.put_nowait((name, epoch, status))
            self.done[name].put_nowait((status, data))

        self.workers = [Thread(target=run, args=(n,)) for n in tickets]
        for worker in self.workers:
            worker.start()
        require(self.done[self.fast].get(timeout=5) == ("history", self.expected), "early completion")
        require(self.ready[self.held].is_set() and self.done[self.held].empty(), "held")
        require(gate.read(self.fast, tickets[self.fast], lambda: None) == ("duplicate", ()), "duplicate")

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
                name, epoch, status = self.acks.get_nowait()
            except Empty:
                break
            require(epoch == self.gate.epoch and receipts[name] == "unknown", "receipt identity")
            receipts[name] = status
        require(receipts[self.held] == "revoked" and
                receipts[self.fast] == ("history" if self.gate.epoch == 1 else "unknown"), "receipt")
        return dict(epoch=self.gate.epoch, started=2, completed=self.fast, rows=12,
                    revoked=self.held, revokedRows=0, receipts=receipts, inactiveDenied=2,
                    staleDenied=self.stale, joined=2, duplicateDenied=True, retry=False)
