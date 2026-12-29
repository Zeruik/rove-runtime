# SPDX-License-Identifier: MIT
"""Opt-in, single-consumer FIFO for ordinary RN1 subscriptions."""
from collections import deque
from . import rove_node as rn


class Ordinary(rn.Node):
    """Specialize only plain events. Preserve existing Node for other intents."""
    def feed(self,line):
        if self.pending or self.model_busy:
            return super().feed(line)
        m=rn.decode(line)
        k=m["kind"]
        intent=self.intents.get(k)
        if intent is None or intent.predict is not None or intent.delta:
            return super().feed(line)
        seq,stamp=self.last.get(k,(0,-1))
        t=m["capture"]
        if m["seq"]!=seq+1 or t<=stamp:
            raise ValueError("gap, duplicate or old capture")
        now=m["visible"]
        if self.closed or now<self.now:
            self.closed=True
            raise ValueError("closed or clock regression, start a new session")
        self.now=now
        self.last[k]=(m["seq"],t)
        event="measurement" if now-t<intent.age else "late"
        return [{"schema":"RN1","source":"lab","event":event,"at":now,**m}]


class Inbox:
    """Terminal on overflow, cancellation or uncertain callback. No retry."""
    def __init__(self,subscriber,capacity):
        if type(capacity) is not int or not 1<=capacity<=256:
            raise ValueError("capacity")
        self._sub=subscriber
        self._queue=deque()
        self.capacity=capacity
        self.state="open"
        self.issued=self.completed=self.rejected=self.cancelled=0
        self.unknown=None
        self._busy=False

    def offer(self,line):
        if self.state!="open" or self._busy:
            raise RuntimeError("closed or reentrant offer")
        if type(line) is not bytes or not 0<len(line)<=128:
            raise ValueError("frame size")
        if len(self._queue)>=self.capacity:
            self.state="overflow"
            self.rejected+=1
            return False
        self.issued+=1
        self._queue.append((self.issued,line))
        return True

    def cancel(self):
        self.cancelled+=len(self._queue)
        self._queue.clear()
        if self.state in ("open","overflow"):
            self.state="cancelled"

    def consume(self,callback):
        if self._busy or not self._queue:
            raise RuntimeError("busy or empty")
        ticket,line=self._queue.popleft()
        self._busy=True
        try:
            try:
                events=self._sub.feed(line)
            except ValueError:
                self.state="invalid"
                self.rejected+=1
                self.cancel()
                raise
            callback(ticket,events)
            self.completed+=1
        except BaseException:
            if self.state!="invalid":
                self.unknown=ticket
                self.state="unknown"
                self.cancel()
            raise
        finally:
            self._busy=False
