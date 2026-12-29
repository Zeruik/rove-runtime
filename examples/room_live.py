# SPDX-License-Identifier: MIT
"""RLP1 synthetic room. No arguments means ordinary subscription without evidence."""
import argparse
import asyncio
from dataclasses import asdict
from io import BytesIO
import json
from pathlib import Path
import sys
from time import perf_counter_ns

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.room_receipts import Room,BODY
from tools import live_progress as live, rove_graph, rove_fanout
from tools.observation_evidence import Scope
from tools.async_evidence import AsyncEvidence
from tools import recovery_counts as counters

BASE=ROOT/"build"/"room-live"
READERS=(("ordinary",1),("lagging",1),("humidity",2))


def summary(v):
    return dict(asdict(v),unknown_processing=v.unknown_processing)


async def run(mode,base=BASE,graph=rove_graph,fanout=rove_fanout,observe=None,
              *,writer_factory=AsyncEvidence,readers_done=None,counts=False,cut_sink=None):
    if counts and mode!="async":
        raise ValueError("counts_require_async")
    cuts=count_error=None
    if mode not in ("ordinary","snapshot","append","async"):
        raise ValueError("invalid_mode")
    source=Room(graph)
    hub=fanout.Fanout(source)
    scope=Scope(BODY,hub.session,READERS)
    root=base/hub.session
    archive=BytesIO()
    readers={name:hub.join(name,t.name,t.schema,2 if name=="lagging" else 6)
             for name,k in READERS for t in source.topics.values() if t.kind==k}
    writer=None
    closed=None
    monitors={}
    values={key:[] for key in readers}
    started=perf_counter_ns()

    def record(name,event):
        if writer is not None:
            admitted=writer.offer(name,[perf_counter_ns()-started,event])
            if observe:
                observe(name,dict(admitted=admitted,**writer.status()["readers"][name]),root,False)
        elif name in monitors:
            view=monitors[name].push([perf_counter_ns()-started,event])
            if observe:
                observe(name,view,root,archive.getvalue().endswith(b"END "+BODY.encode()+b"\n"))

    async def drain(name):
        reader=readers[name]
        while True:
            e=await reader.read()
            record(name,e)
            if e["event"]=="end":
                return
            if e["event"]!="observation":
                continue
            n=e["seq"]
            if name=="humidity" and n==2:
                record(name,reader.stop(revoke=True))
                return
            values[name].append(e["row"]["value"])
            if (writer is not None or name in monitors) and not (name=="ordinary" and n==2):
                record(name,dict(schema="RDR1",session=hub.session,reader=name,generation=1,
                                 kind=e["kind"],event="processed",seq=n))

    if mode=="append":
        if base.resolve()!=base:
            raise ValueError("unexpected_root")
        root.mkdir(parents=True)
    try:
        if mode=="async":
            writer=writer_factory(scope,root)
        elif mode!="ordinary":
            for name,_ in READERS:
                monitors[name]=live.Progress(scope.binding(name),root/name if mode=="append" else None)
                if observe:
                    observe(name,monitors[name].read(),root,False)
        _,_,receipt=await asyncio.gather(drain("ordinary"),drain("humidity"),hub.start(archive))
        await drain("lagging")
        source_elapsed=perf_counter_ns()-started
        if readers_done:
            readers_done(writer,values)
        if counts:
            offered=writer.status()
            try:
                if not await asyncio.to_thread(writer.directory_ready.wait,10) or not writer.created:
                    raise ValueError("directory_unavailable")
                cuts=counters.Cuts(root,scope)
                first=await asyncio.to_thread(cuts.offered,offered)
                if cut_sink:
                    cut_sink(first)
            except (OSError,ValueError) as exc:
                count_error=str(exc) if type(exc) is ValueError else type(exc).__name__
    finally:
        if writer is not None:
            closed=await asyncio.to_thread(writer.close,10)
            if closed["timedOut"]:
                print(json.dumps(closed),file=sys.stderr,flush=True)
                closed=await asyncio.to_thread(writer.close,None)
        for monitor in monitors.values():
            monitor.close()
    elapsed=perf_counter_ns()-started
    raw=archive.getvalue()
    if receipt["sha256"]!=BODY:
        raise ValueError("unexpected_fixture")
    report=dict(mode=mode,session=hub.session,values=values,archiveBytes=len(raw),
                elapsedNs=elapsed,sourceNs=source_elapsed,readers={},journalBytes=sum(m.used for m in monitors.values()))
    if counts:
        report["counts"]=dict(error=count_error,cost=cuts.cost if cuts else [])
    if closed is not None:
        report["persistence"]=closed
        report["journalBytes"]=sum(slot["committedBytes"] for slot in closed["readers"].values())
    if mode in ("append","async"):
        # Root creation failure cannot authorize writing into an existing directory.
        if closed is not None and not writer.created:
            report["archiveStored"]=False
            return report
        with (root/"archive.rn1").open("xb") as f:
            live.j.sync(f,raw)
        report["archiveStored"]=True
        if counts and not count_error:
            try:
                final=await asyncio.to_thread(cuts.joined,closed)
                if cut_sink:
                    cut_sink(final)
            except (OSError,ValueError) as exc:
                report["counts"]["error"]=str(exc) if type(exc) is ValueError else type(exc).__name__
    if closed is not None:
        for name,slot in closed["readers"].items():
            if slot["failure"] or slot["rejected"] or slot["terminal"]=="open":
                report["readers"][name]=dict(final="incomplete")
                continue
            prefix=live.poll(root/name,scope.binding(name))
            if prefix.view.revision!=slot["committed"]:
                raise ValueError("progress_changed")
            joined=prefix.finish(raw)
            report["readers"][name]=dict(progress=summary(prefix.view),final="verified_archive",
                                          facts=[r["local"] for r in joined["rows"]])
    for name,monitor in monitors.items():
        view=monitor.read()
        result=dict(progress=summary(view),final="summary_only")
        if mode=="append":
            prefix=live.poll(root/name,scope.binding(name))
            if prefix.view!=view:
                raise ValueError("progress_changed")
            joined=prefix.finish(raw)
            result.update(final="verified_archive",facts=[r["local"] for r in joined["rows"]])
        report["readers"][name]=result
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--mode",choices=["ordinary","snapshot","append","async"],default="ordinary")
    mode.add_argument("--inspect",metavar="SESSION")
    p.add_argument("--reader",choices=list(dict(READERS)),default="ordinary")
    p.add_argument("--counts",action="store_true",help="store async counters or query a closed session")
    args=p.parse_args()
    if args.inspect is not None:
        scope=Scope(BODY,args.inspect,READERS)
        root=BASE/scope.session
        if root.resolve()!=root:
            raise ValueError("unexpected_root")
        if args.counts:
            return counters.inspect(root,scope)
        prefix=live.poll(root/args.reader,scope.binding(args.reader))
        return dict(progress=summary(prefix.view),ignoredTail=prefix.trailing)
    def observe(name,v,root,sealed):
        if name==args.reader:
            print(json.dumps(dict(progress=v if isinstance(v,dict) else summary(v))),flush=True)
    return asyncio.run(run(args.mode,observe=observe,counts=args.counts))


if __name__=="__main__":
    try:
        result=main()
        print(json.dumps(result))
        if result.get("counts",{}).get("error"):
            sys.exit("Counter evidence unavailable. No retry.")
        if "persistence" in result and not result["persistence"]["complete"]:
            sys.exit("Incomplete evidence. No retry.")
    except (OSError,ValueError) as exc:
        sys.exit("Progress unavailable. No retry. "+(str(exc) if type(exc) is ValueError else type(exc).__name__))
