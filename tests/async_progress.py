# SPDX-License-Identifier: MIT
"""RLA1 offline comparison and deterministic storage barriers, no device or socket."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from time import perf_counter_ns,process_time_ns

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from examples import room_live as demo
from tools import live_progress as live
from observation_package import unpack,V1
from evidence_package import MCP,mcp_query
from evidence_cli import PIN

EXPECTED=dict(ordinary=[21000,21100,21200,21400,21500],humidity=[45000],lagging=[])
COUNTS=dict(ordinary=11,humidity=4,lagging=2)
MODES=["ordinary","snapshot","append","async"]


def assert_accounted(status):
    assert not status["retry"]
    for name,r in status["readers"].items():
        assert r["accepted"]+r["rejected"]==COUNTS[name]
        assert r["committed"]+r["pending"]+r["unknown"]==r["accepted"]
        assert r["peak"]<=status["capacity"]


class Interrupted(live.Progress):
    crash=False

    def _store(self,frame):
        if b'"processed"' in frame and self._view.binding[2]=="ordinary":
            live.j.sync(self._data,frame)
            if self.crash:
                os._exit(73)
            raise OSError("injected_after_data_sync")
        super()._store(frame)


class FaultWriter(demo.AsyncEvidence):
    def _open(self,binding,path):
        return Interrupted(binding,path)


def cold(base):
    folder=Path.cwd()
    assert folder.parent==ROOT/"build" and folder.name.startswith("rla-")
    if base=="crash":
        Interrupted.crash=True
        asyncio.run(demo.run("async",folder,writer_factory=FaultWriter))
        raise AssertionError("crash hook missed")
    root=folder/sys.stdin.readline().strip()
    assert root.parent==folder and root.resolve()==root
    scope=demo.Scope(demo.BODY,root.name,demo.READERS)
    prefix=live.poll(root/"ordinary",scope.binding("ordinary"))
    if base=="unsealed":
        assert prefix.trailing and prefix.view.pending==1 and not prefix.view.confirmed
        assert not (root/"archive.rn1").exists()
    else:
        raw=(root/"archive.rn1").read_bytes()
        result=prefix.finish(raw)
        assert result["rows"][1]["local"]["processing"]=="unknown"
        assert result["rows"][3]["local"]["delivery"]=="expired"
        assert prefix.view.confirmed==4
    print(json.dumps(dict(phase=prefix.view.phase,confirmed=prefix.view.confirmed,
                          pending=prefix.view.pending,tail=prefix.trailing)))


def restart(base,session):
    def launch(mode,key=""):
        return subprocess.run([sys.executable,"-I","-B","-S",str(Path(__file__).resolve()),mode],
                              cwd=base,input=key.encode(),capture_output=True,timeout=25)
    def inspect(mode,key):
        p=launch(mode,key)
        assert p.returncode==0,p.stderr[:300]
        return json.loads(p.stdout)
    clean=inspect("inspect",session)
    before=set(base.iterdir())
    crash=launch("crash")
    assert crash.returncode==73,crash.stderr[:300]
    root,=set(base.iterdir())-before
    files={p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
    after=inspect("unsealed",root.name)
    assert files=={p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
    return dict(normal=clean,exitCode=crash.returncode,interrupted=after)


async def faults(base,graph,fanout):
    outcomes={}
    for capacity in (16,4):
        entered,release=threading.Event(),threading.Event()
        class Gate(demo.AsyncEvidence):
            def __init__(self,scope,root):
                super().__init__(scope,root,capacity=capacity)
                # Test setup only. No source events released until the writer is blocked.
                assert entered.wait(10)

            def _open(self,binding,path):
                if binding[2]=="ordinary":
                    entered.set()
                    if not release.wait(15):
                        raise TimeoutError("gate")
                return super()._open(binding,path)

        def done(writer,values):
            assert values==EXPECTED and entered.is_set() and not release.is_set()
            waiting=writer.close(0)
            assert waiting["timedOut"] and not waiting["joined"] and not waiting["complete"]
            assert_accounted(waiting)
            r=waiting["readers"]["ordinary"]
            assert r["confirmed"]==r["committed"]==0 and r["pending"]==min(11,capacity)
            assert r["rejected"]==max(0,11-capacity)
            outcomes[str(capacity)]=dict(waiting=waiting)
            release.set()

        try:
            result=await demo.run("async",base,graph,fanout,writer_factory=Gate,readers_done=done)
        finally:
            release.set()
        final=result["persistence"]
        assert_accounted(final)
        assert final["timeouts"]==1 and final["joined"] and final["complete"]==(capacity==16)
        assert final["readers"]["humidity"]["terminal"]=="revoked"
        assert final["readers"]["lagging"]["terminal"]=="end"
        assert final["readers"]["ordinary"]["committed"]==min(11,capacity)
        if capacity==4:
            assert result["readers"]["ordinary"]["final"]=="incomplete"
            assert final["readers"]["ordinary"]["stop"]=="full"
        outcomes[str(capacity)]["drained"]=final

    owners=[]
    result=await demo.run("async",base,graph,fanout,writer_factory=FaultWriter,
                          readers_done=lambda owner,_:owners.append(owner))
    assert result["values"]==EXPECTED and result["archiveStored"]
    status=result["persistence"]
    assert_accounted(status)
    failed=status["readers"]["ordinary"]
    assert failed["failure"]=="OSError" and failed["committed"]==1
    assert failed["confirmed"]==0 and not status["complete"]
    frames=owners[0].unresolved("ordinary")
    assert len(frames)==failed["unknown"] and json.loads(frames[0])[1]["event"]=="processed"
    assert status["readers"]["humidity"]["terminal"]=="revoked"
    folder=base/result["session"]
    prefix=live.poll(folder/"ordinary",(demo.BODY,folder.name,"ordinary",1))
    assert prefix.trailing and prefix.view.confirmed==0
    outcomes["syncError"]=dict(status=status,unresolvedBytes=sum(map(len,frames)),tail=prefix.trailing,
                               actualBytes=sum(p.stat().st_size for p in folder.glob("*/*")))
    return outcomes


async def compare(base,graph,fanout):
    runs=[]
    for k in range(4):
        for mode in MODES[k:]+MODES[:k]:
            start=perf_counter_ns()
            cpu=process_time_ns()
            result=await demo.run(mode,base,graph,fanout)
            cpu=process_time_ns()-cpu
            total=perf_counter_ns()-start
            assert result["values"]==EXPECTED and result["archiveBytes"]==389
            folder=base/result["session"]
            recorded=mode in ("append","async")
            assert folder.exists()==recorded
            if recorded:
                assert result["archiveStored"]
                assert sum(f.stat().st_size for f in folder.glob("*/*"))==result["journalBytes"]
            if mode!="ordinary":
                views=result["readers"]
                v=views["ordinary"]["progress"]
                assert (v["confirmed"],v["last_ack"],v["unknown_processing"],v["expired"])==(4,6,1,1)
                assert views["lagging"]["progress"]["gaps"]==6
                assert views["humidity"]["progress"]["phase"]=="revoked"
                assert views["humidity"]["progress"]["last_ack"]==1
                if recorded:
                    assert all(row["final"]=="verified_archive" for row in views.values())
                    assert views["ordinary"]["facts"][1]["processing"]=="unknown"
                    assert views["humidity"]["facts"][1]["processing"]=="unknown"
            if mode=="async":
                last=folder
                assert_accounted(result["persistence"])
                assert result["persistence"]["complete"] and not result["persistence"]["timeouts"]
            runs.append(dict(mode=mode,sourceNs=result["sourceNs"],drainedNs=result["elapsedNs"],
                             totalNs=total,cpuNs=cpu,stored=result["journalBytes"]+389*recorded,
                             persistence=result.get("persistence")))
    return last,runs,await faults(base,graph,fanout)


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
    last,runs,errors=asyncio.run(compare(base,old.rove_graph,old.rove_fanout))
    raw=(last/"archive.rn1").read_bytes()
    assert raw==(mcp.ROOT/"room.rn1").read_bytes()
    archive=old.history(last/"archive.rn1",expected_sha256=demo.BODY)
    assert len(archive)==9
    scope=prior.Scope(demo.BODY,last.name,demo.READERS)
    for key,kind in demo.READERS:
        prefix=live.poll(last/key,scope.binding(key))
        evidence=prior.query(raw,scope,key,snapshot=prior.Snapshot.read(last/key))
        assert evidence==prefix.finish(raw)
        page,cov=mcp_query(mcp,"room","temperature" if kind==1 else "humidity")
        assert cov["fileSha256"]==evidence["archive"]["file"]
        assert [x["observation"] for x in evidence["rows"]]==[r for r in archive if r["kind"]==kind]
        assert [x["value"] for x in page["rows"]]==[r["value"] for r in archive if r["kind"]==kind]
        assert all(x["local"]["history"]=="unknown" for x in evidence["rows"])
    assert not any(t.name=="RoveEvidence" for t in threading.enumerate())
    return dict(platform=sys.platform,python=sys.version.split()[0],runs=runs,scenarios=errors,
                cold=restart(base,last.name),values=EXPECTED,sdk=V1,mcp=MCP,evidence=PIN)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if len(sys.argv)>1:
        cold(sys.argv[1])
    else:
        with tempfile.TemporaryDirectory(dir=ROOT/"build",prefix="rla-") as tmp:
            print(json.dumps(accept(Path(tmp)),separators=(",",":")))
