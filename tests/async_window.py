# SPDX-License-Identifier: MIT
"""Pause a real ack between its two RDJ1 barriers. No timing-based pass criterion."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import threading

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from examples import room_live as demo
from tools import live_progress as live
from receipt_restart import source


def test(base):
    raw,original,events=asyncio.run(source(False))
    scope=demo.Scope(demo.BODY,original[1],demo.READERS)
    binding=scope.binding("ordinary")
    ready,release=threading.Event(),threading.Event()

    class Split(live.Progress):
        def _store(self,frame):
            if b'"processed"' not in frame:
                return super()._store(frame)
            live.j.sync(self._data,frame)
            ready.set()
            if not release.wait(15):
                raise TimeoutError
            live.j.sync(self._marks,live.j.MARK.pack(self._data.tell(),live.sha256(frame).digest()))
            self.used+=len(frame)+live.j.MARK.size

    class Writer(demo.AsyncEvidence):
        def _open(self,binding,path):
            return Split(binding,path)

    root=base/"window"
    owner=Writer(scope,root,capacity=2)
    one=[1,dict(events[0],reader="ordinary")]
    ack=[2,dict(schema="RDR1",session=scope.session,reader="ordinary",generation=1,
                kind=1,event="processed",seq=1)]
    try:
        assert owner.offer("ordinary",one) and owner.offer("ordinary",ack)
        assert ready.wait(10)
        # One in flight, one queued. Later producer mutations do not change the accepted frame.
        two=[3,dict(events[1],reader="ordinary")]
        assert owner.offer("ordinary",two)
        two[1]["seq"]=99
        assert not owner.offer("ordinary",[4,dict(events[2],reader="ordinary")])
        current=live.poll(root/"ordinary",binding)
        assert current.trailing and current.view.confirmed==0
        stalled=owner.close(0)
        s=stalled["readers"]["ordinary"]
        assert stalled["timedOut"] and (s["committed"],s["pending"],s["rejected"])==(1,2,1)
        assert s["confirmed"]==0 and s["stop"]=="full"
        assert not owner.offer("ordinary",ack)
    finally:
        release.set()
        closed=owner.close(10)
    assert closed["joined"] and not closed["complete"]
    after=live.poll(root/"ordinary",binding,previous=current)
    final=closed["readers"]["ordinary"]
    assert final["committed"]==3 and final["confirmed"]==1 and final["rejected"]==2
    assert after.view.through==2 and after.view.pending==2 and not after.trailing
    assert not owner.unresolved("ordinary")
    replay=demo.AsyncEvidence(scope,base/"duplicate")
    try:
        assert replay.offer("ordinary",one) and replay.offer("ordinary",ack)
        assert not replay.offer("ordinary",ack)
    finally:
        stopped=replay.close(10)
    assert stopped["readers"]["ordinary"]["stop"]=="unmatched_ack"
    assert stopped["readers"]["ordinary"]["confirmed"]==1
    return dict(platform=sys.platform,held=s,drained=final,duplicate="unmatched_ack",
                ignoredBytes=current.trailing,closedAdmissionRejected=True,archiveBytes=len(raw))


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT/"build",prefix="rla-") as tmp:
        print(json.dumps(test(Path(tmp)),separators=(",",":")))
