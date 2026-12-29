# SPDX-License-Identifier: MIT
"""Offline cold queries during actual reader handoffs. Pinned kits, synthetic input only."""
import asyncio
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from examples import room_live as demo
from tools import live_progress as live
from observation_package import unpack,V1
from evidence_package import MCP,mcp_query
from evidence_cli import PIN


def require_error(fn,expected):
    try:
        fn()
    except ValueError as exc:
        assert str(exc)==expected,(str(exc),expected)
        return expected
    raise AssertionError("unexpected success")


def inspect_worker():
    folder=Path.cwd()
    assert folder.parent.parent==ROOT/"build" and folder.parent.name.startswith("rlp-")
    scope=demo.Scope(demo.BODY,folder.name,demo.READERS)
    assert not (folder/"archive.rn1").exists()
    prefix=live.poll(folder/"ordinary",scope.binding("ordinary"))
    print(json.dumps(demo.summary(prefix.view)))


def faults(base,root,binding,raw,last):
    data,marks=last.snapshot.data,last.snapshot.marks
    packets=[json.loads(line) for line in data.splitlines()[1:]]
    reasons={}
    def copy(name,a,b):
        folder=base/name
        folder.mkdir()
        (folder/"events").write_bytes(a)
        (folder/"marks").write_bytes(b)
        return folder
    for name,a,b,why in (("short",data[:-1],marks,"truncated_frame"),
                         ("fragment",data,marks[:-1],"partial_marker"),
                         ("corrupt",data[:-1]+b"!",marks,"damaged_frame")):
        path=copy(name,a,b)
        reasons[name]=require_error(lambda:live.poll(path,binding),why)
    # Keep both real file handles open. Simulate the interval between the two syncs.
    split=base/"in_flight"
    split.mkdir()
    offset=live.j.MARK.unpack(marks[live.j.MARK.size:2*live.j.MARK.size])[0]
    stop=live.j.MARK.unpack(marks[2*live.j.MARK.size:3*live.j.MARK.size])[0]
    with (split/"events").open("xb") as payload,(split/"marks").open("xb") as index:
        live.j.sync(payload,data[:offset])
        live.j.sync(index,marks[:2*live.j.MARK.size])
        before=live.poll(split,binding)
        live.j.sync(payload,data[offset:stop])
        partial=live.poll(split,binding,previous=before)
        assert partial.view==before.view and partial.view.confirmed==0 and partial.trailing>0
        live.j.sync(index,marks[2*live.j.MARK.size:3*live.j.MARK.size])
        committed=live.poll(split,binding,previous=partial)
        assert committed.view.confirmed==1 and not committed.trailing
    old_marks=marks[:-2*live.j.MARK.size]
    cut=live.j.MARK.unpack(old_marks[-live.j.MARK.size:])[0]
    old=copy("old",data[:cut],old_marks)
    assert live.poll(old,binding).view.current=="unknown"
    reasons["regression"]=require_error(lambda:live.poll(old,binding,previous=last),"prefix_changed")
    tail=live.poll(copy("tail",data,old_marks),binding)
    assert tail.trailing>0 and tail.view.pending==6 and tail.view.last_ack==5
    reasons["incomplete"]=require_error(lambda:tail.finish(raw),"incomplete")
    reasons["scope"]=require_error(lambda:live.poll(root/"ordinary",
        (binding[0],"0"*32,*binding[2:])),"session_mismatch")
    reasons["archive"]=require_error(lambda:last.finish(raw[:-1]),"archive digest or trailing bytes")
    start=live.initial(binding)
    delivered=live.advance(start,packets[0])
    acked=live.advance(delivered,packets[1])
    reasons["duplicate"]=require_error(lambda:live.advance(acked,packets[1]),"unmatched_ack")
    for key,value in (("session","0"*32),("generation",2),("seq",True)):
        bad=[packets[1][0],dict(packets[1][1],**{key:value})]
        reasons[key]=require_error(lambda:live.advance(delivered,bad),"unmatched_ack")
    humid=(binding[0],binding[1],"humidity",2)
    v=live.poll(root/"humidity",humid).view
    assert v.phase=="revoked" and v.last_ack==1 and v.unknown_processing==1
    ack=[v.elapsed_ns,dict(packets[1][1],reader="humidity",kind=2,seq=2)]
    reasons["revoked"]=require_error(lambda:live.advance(v,ack),"terminal")
    writer=live.Progress(binding,base/"bounded",budget=256)
    reasons["capacity"]=require_error(lambda:writer.push(packets[0]),"byte_limit")
    assert writer.failed and writer.closed and writer.used<=256
    assert live.poll(base/"bounded",binding).view.revision==0
    # Full 128-row cap in memory. A gap consumes sequence space too.
    gap=dict(schema="RFM1",session=binding[1],reader="ordinary",kind=1,generation=1,
             event="gap",first=1,last=128,causes={"overflow":128},at=0)
    full=live.advance(start,[0,gap])
    reasons["row_cap"]=require_error(lambda:live.advance(full,packets[0]),"row_limit")
    return reasons


async def exercise(base,graph,fanout):
    traces={}
    summaries={}
    latest={}
    for mode in ("ordinary","snapshot","append"):
        stream=traces[mode]={key:[] for key,_ in demo.READERS}
        def observe(key,v,root,sealed):
            if mode=="append":
                prefix=live.poll(root/key,v.binding,previous=latest.get(key))
                assert prefix.view==v and not prefix.trailing
                latest[key]=prefix
                if key=="ordinary" and v.revision==1:
                    assert not sealed and not (root/"archive.rn1").exists()
                    result=subprocess.run([sys.executable,"-I","-B","-S",str(Path(__file__).resolve()),"inspect"],
                                          cwd=root,timeout=15,capture_output=True,check=True)
                    assert json.loads(result.stdout)==json.loads(json.dumps(demo.summary(v)))
                    assert v.confirmed==0 and v.pending==1
            stream[key].append((v.revision,v.through,v.delivered,v.confirmed,v.last_ack,
                                v.unknown_processing,v.expired,v.gaps,v.phase,sealed))
        r=await demo.run(mode,base,graph,fanout,observe)
        summaries[mode]=r
        if mode!="append":
            assert not (base/r["session"]).exists()
    assert not any(traces["ordinary"].values()) and traces["snapshot"]==traces["append"]
    assert summaries["ordinary"]["values"]==summaries["snapshot"]["values"]==r["values"]
    assert r["values"]==dict(ordinary=[21000,21100,21200,21400,21500],lagging=[],humidity=[45000])
    root=base/r["session"]
    raw=(root/"archive.rn1").read_bytes()
    assert latest["ordinary"].view.unknown_processing==1 and latest["ordinary"].view.confirmed==4
    assert latest["ordinary"].view.last_ack==6 and latest["ordinary"].view.expired==1
    assert latest["lagging"].view.gaps==6
    assert sum(p.stat().st_size for p in root.glob("*/*"))==r["journalBytes"]
    for key,prefix in latest.items():
        facts=r["readers"][key]["facts"]
        assert sum(x["processing"]=="confirmed" for x in facts)==prefix.view.confirmed
        assert sum(x["delivery"]=="delivered" for x in facts)==prefix.view.delivered
        assert sum(x["delivery"]=="gap" for x in facts)==prefix.view.gaps
        assert all(x["send"]=="unknown" for x in facts)
    assert r["readers"]["ordinary"]["facts"][1]["processing"]=="unknown"
    assert r["readers"]["humidity"]["facts"][2]["delivery"]=="unknown"
    errors=faults(base,root,latest["ordinary"].view.binding,raw,latest["ordinary"])
    # Same workload without a blocking observer, single descriptive run per mode.
    costs={}
    for mode in ("ordinary","snapshot","append"):
        trial=await demo.run(mode,base,graph,fanout)
        assert trial["values"]==r["values"]
        costs[mode]=dict(elapsedNs=trial["elapsedNs"],journalBytes=trial["journalBytes"],
                         archiveStored=389 if mode=="append" else 0,
                         viewJsonBytes=sum(len(live.j.encode(e["progress"])) for e in trial["readers"].values()))
    return root,latest,dict(platform=sys.platform,python=sys.version.split()[0],trace=traces["append"],
           costs=costs,rejected=errors,observedBytes=r["journalBytes"],archiveBytes=len(raw),
           independentReadBeforeAck=True,splitAck=[0,0,1])


def accept(base):
    sdk,lab,frozen=base/"sdk",base/"mcp",base/"frozen"
    unpack(ROOT/"build/obs-release/final.zip",V1,sdk)
    unpack(ROOT/"build/mcp-kit/rove-history-mcp-lab.zip",MCP,lab)
    unpack(ROOT/"build/evidence-kit/rove-observation-evidence-v1-dev.zip",PIN,frozen)
    sys.path[:0]=[str(sdk),str(lab/"tools"),str(base)]
    import rove_observation as old
    import observation_mcp as mcp
    from frozen.tools import observation_evidence as prior
    assert sdk in Path(old.__file__).parents and lab in Path(mcp.rn.__file__).parents
    assert frozen in Path(prior.__file__).parents
    root,latest,report=asyncio.run(exercise(base,old.rove_graph,old.rove_fanout))
    raw=(root/"archive.rn1").read_bytes()
    assert raw==(mcp.ROOT/"room.rn1").read_bytes()
    decoded=old.history(root/"archive.rn1",expected_sha256=demo.BODY)
    assert len(decoded)==9
    scope=prior.Scope(demo.BODY,root.name,demo.READERS)
    for key,kind in demo.READERS:
        snapshot=prior.Snapshot.read(root/key)
        previous=prior.query(raw,scope,key,snapshot=snapshot)
        assert previous==latest[key].finish(raw)
        page,coverage=mcp_query(mcp,"room","temperature" if kind==1 else "humidity")
        assert coverage["fileSha256"]==previous["archive"]["file"]
        assert [x["observation"] for x in previous["rows"]]==[r for r in decoded if r["kind"]==kind]
        assert [v["value"] for v in page["rows"]]==[x["observation"]["value"] for x in previous["rows"]]
    return dict(report,sdk=V1,mcp=MCP,evidence=PIN)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if sys.argv[1:]==["inspect"]:
        inspect_worker()
    else:
        with tempfile.TemporaryDirectory(dir=ROOT/"build",prefix="rlp-") as tmp:
            print(json.dumps(accept(Path(tmp)),separators=(",",":")))
