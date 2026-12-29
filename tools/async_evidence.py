# SPDX-License-Identifier: MIT
"""RLA1. A single, explicitly drained writer for bounded trusted RLP1 sessions."""
from collections import deque
from dataclasses import dataclass
import json
import threading
from . import live_progress as live


@dataclass
class _Slot:
    admitted: live.View
    committed: live.View
    rejected: int = 0
    peak: int = 0
    failure: str = ""
    stopped: str = ""
    stored: int = 0


class AsyncEvidence:
    """A trusted owner supplies the root. No caller-supplied paths in receipt events."""
    def __init__(self, scope, root, *, capacity=16):
        live.check(type(capacity) is int and 1<=capacity<=128,"capacity")
        # Fixed slot names for this lab. Never interpolate untrusted reader keys.
        live.check(scope.readers == (("ordinary",1),("lagging",1),("humidity",2)), "room_slots")
        self._slots={}
        for name,_ in scope.readers:
            start=live.initial(scope.binding(name))
            self._slots[name]=_Slot(start,start)
        self._capacity=capacity
        self._root=root
        self.created=False
        self.directory_ready=threading.Event()
        self._condition=threading.Condition()
        self._queue=deque()
        self._unresolved={name:[] for name in self._slots}
        self._closing=False
        self._timeouts=0
        self._worker=threading.Thread(target=self._run,name="RoveEvidence",daemon=False)
        self._worker.start()

    def offer(self,name,packet):
        """Return admission only. A False result never rolls back a prior admission."""
        frame=live.j.encode(packet)
        with self._condition:
            s=self._slots[name]
            if self._closing or s.failure or s.stopped:
                s.rejected+=1
                if not s.stopped:
                    s.stopped="closing" if self._closing else "storage_failed"
                return False
            outstanding=s.admitted.revision-s.committed.revision
            if outstanding>=self._capacity or len(frame)>live.FRAME:
                s.stopped="full" if outstanding>=self._capacity else "frame_limit"
                s.rejected+=1
                return False
            try:
                updated=live.advance(s.admitted,json.loads(frame))
            except ValueError as exc:
                s.stopped=str(exc)
                s.rejected+=1
                return False
            self._queue.append((name,frame))
            s.admitted=updated
            s.peak=max(s.peak,outstanding+1)
            self._condition.notify()
            return True

    def _fail(self,name,error):
        with self._condition:
            s=self._slots[name]
            s.failure=s.failure or type(error).__name__

    def _open(self,binding,path):
        return live.Progress(binding,path)

    def _run(self):
        writers={}
        try:
            live.check(self._root.resolve()==self._root,"unexpected_root")
            self._root.mkdir(parents=True)
            self.created=True
            self.directory_ready.set()
            for name,s in self._slots.items():
                try:
                    writer=self._open(s.committed.binding,self._root/name)
                    writers[name]=writer
                    with self._condition:
                        s.stored=writer.used
                except Exception as exc:
                    self._fail(name,exc)
            while True:
                with self._condition:
                    self._condition.wait_for(lambda:self._queue or self._closing)
                    if not self._queue:
                        return
                    name,frame=self._queue.popleft()
                    s=self._slots[name]
                    if s.failure:
                        self._unresolved[name].append(frame)
                        continue
                try:
                    writer=writers[name]
                    view=writer.push(json.loads(frame))
                    with self._condition:
                        s.committed=view
                        s.stored=writer.used
                except Exception as exc:
                    self._unresolved[name].append(frame)
                    self._fail(name,exc)
        except Exception as exc:
            with self._condition:
                self._closing=True
                while self._queue:
                    name,frame=self._queue.popleft()
                    self._unresolved[name].append(frame)
            for name in self._slots:
                self._fail(name,exc)
        finally:
            self.directory_ready.set()
            for name,writer in writers.items():
                try:
                    writer.close()
                except Exception as exc:
                    self._fail(name,exc)

    def unresolved(self,name):
        """Return exact uncertain admissions to the owner after join. Never resubmit."""
        live.check(not self._worker.is_alive(),"still_running")
        return tuple(self._unresolved[name])

    def status(self):
        with self._condition:
            readers={}
            for name,s in self._slots.items():
                submitted=s.admitted.revision
                v=s.committed
                remainder=submitted-v.revision
                readers[name]=dict(accepted=submitted,rejected=s.rejected,committed=v.revision,
                    pending=0 if s.failure else remainder,unknown=remainder if s.failure else 0,
                    peak=s.peak,stop=s.stopped,failure=s.failure,committedBytes=s.stored,
                    confirmed=v.confirmed,lastAck=v.last_ack,terminal=v.phase)
            joined=not self._worker.is_alive()
            ok=joined and self._closing and all(
                not (r["rejected"] or r["failure"] or r["pending"] or r["unknown"])
                and r["terminal"] in ("end","revoked") for r in readers.values())
            return dict(version="RLA1",capacity=self._capacity,readers=readers,
                        closing=self._closing,joined=joined,timeouts=self._timeouts,
                        complete=ok,retry=False)

    def close(self,timeout=10):
        """Wait outside the producer loop. After a timeout retain this handle and join again."""
        with self._condition:
            self._closing=True
            self._condition.notify_all()
        self._worker.join(timeout)
        timed_out=self._worker.is_alive()
        if timed_out:
            with self._condition:
                self._timeouts+=1
        result=self.status()
        result["timedOut"]=timed_out
        if timed_out:
            result["complete"]=False
        return result
