# SPDX-License-Identifier: MIT
"""Optional receipts for the fixed SDK room lesson. Single owner, no resume."""
import asyncio
from dataclasses import asdict
from pathlib import Path
from time import perf_counter_ns
from . import recovery_counts as cuts, live_progress as live
from .async_evidence import AsyncEvidence
from .observation_evidence import Scope, _directory
from .observation_receipts import check

BASE = Path(__file__).resolve().parents[1]/"build"/"room-sdk"
BODY = "5c1b1d10530eba14e2b1d10729cdd8e458f42379bf6a2080b3a2fc847fcda7aa"
SLOTS = (("ordinary",1),("lagging",1),("humidity",2))


def locate(session):
    scope = Scope(BODY,session,SLOTS)
    root = BASE/session
    for folder in (BASE.parent,BASE,root):
        _directory(folder)
    check(root.resolve()==root,"unexpected_root")
    return root,scope


def read(session,reader,*,closed=False):
    """closed=True requires a quiescent folder. Never infer freshness or retry."""
    root,scope = locate(session)
    binding = scope.binding(reader)
    result = dict(version="RQS1",session=session,reader=reader,bodyExpected=BODY,
                  current="unknown",retry=False,prefix=None,joined=None,offered=None,
                  files="unchecked",local="unchecked")
    try:
        prefix = live.poll(root/reader,binding)
        result.update(prefix=dict(asdict(prefix.view),unknown_processing=prefix.view.unknown_processing),
                      trailing=prefix.trailing)
    except (OSError,ValueError,RecursionError):
        result["prefixError"]="unavailable"
    if closed:
        state = cuts.inspect(root,scope)
        result.update(local=state["local"],files=state.get("files","unchecked"))
        if state["offered"]:
            result["offered"]=state["offered"]["readers"][reader]
        if state["joined"] and result["prefix"]:
            r=state["joined"]["readers"][reader]
            if r["committed"]==prefix.view.revision and r["confirmed"]==prefix.view.confirmed:
                result["joined"]=r
            else:
                result["files"]="inconsistent"
    return result


def identity(session):
    check(session._open,"session_not_open")
    return session._hub.session


class Evidence:
    """Bind before Session.start. Finish only after the recorder and all readers stop."""
    def __init__(self,session,*,capacity=16):
        self.scope=Scope(BODY,identity(session),SLOTS)
        self.root=BASE/self.scope.session
        check(self.root.resolve()==self.root,"unexpected_root")
        self.writer=AsyncEvidence(self.scope,self.root,capacity=capacity)
        self.start=perf_counter_ns()
        self.sealed=False

    async def __aenter__(self):
        try:
            ready=await asyncio.to_thread(self.writer.directory_ready.wait,10)
            check(ready and self.writer.created,"storage_unavailable")
            locate(self.scope.session)
            return self
        except BaseException:
            await asyncio.to_thread(self.writer.close,None)
            raise

    async def __aexit__(self,*exc):
        await asyncio.to_thread(self.writer.close,None)

    def offer(self,event):
        check(not self.sealed,"already_closed")
        check(event["session"]==self.scope.session and event["reader"] in cuts.NAMES,"wrong_reader")
        return self.writer.offer(event["reader"],[perf_counter_ns()-self.start,event])

    def processed(self,event):
        check(event["event"]=="observation","not_observation")
        packet={k:event[k] for k in ("session","reader","kind","generation","seq")}
        return self.offer(dict(packet,schema="RDR1",event="processed"))

    async def finish(self,receipt):
        check(not self.sealed and receipt["sha256"]==BODY and receipt["state"]=="complete",
              "unverified_completion")
        self.sealed=True
        log=cuts.Cuts(self.root,self.scope)
        await asyncio.to_thread(log.offered,self.writer.status())
        status=await asyncio.to_thread(self.writer.close,10)
        if status["joined"] and not status["timedOut"]:
            await asyncio.to_thread(log.joined,status)
        return status
