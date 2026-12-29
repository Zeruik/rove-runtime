# SPDX-License-Identifier: MIT
"""RLC1 acceptance using fixed local Python children and disposable synthetic files."""
import asyncio
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from time import perf_counter_ns

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from examples import room_live as demo
from tools import recovery_counts as rc
from async_progress import EXPECTED,FaultWriter
from observation_package import unpack,V1
from evidence_package import MCP,mcp_query
from evidence_cli import PIN

PY=[sys.executable,"-I","-B","-S",str(Path(__file__).resolve())]


def put(path,data):
    with path.open("xb") as f:
        rc.j.sync(f,data)


def stats(base,ref=None):
    scope=demo.Scope(demo.BODY,base.name,demo.READERS)
    state=rc.inspect(base,scope,ref)
    assert state["current"]=="unknown" and not state["retry"]
    return state


async def held(base,mode,graph,fanout):
    entered,release=threading.Event(),threading.Event()
    cuts=[]
    parent=FaultWriter if mode=="error" else demo.AsyncEvidence
    class Gate(parent):
        def __init__(self,scope,folder):
            super().__init__(scope,folder,capacity=16 if mode=="error" else 4)
            assert entered.wait(10)

        def _open(self,binding,path):
            if binding[2]=="ordinary":
                entered.set()
                if not release.wait(20):
                    raise TimeoutError("storage_gate")
            return super()._open(binding,path)

    def readers_done(owner,values):
        assert not release.is_set() and values==EXPECTED
        state=owner.status()["readers"]["ordinary"]
        assert state["confirmed"]==0 and state["pending"]==(11 if mode=="error" else 4)
        if mode=="before_cut":
            os._exit(71)

    def receive(data):
        cuts.append(data)
        if mode=="after_cut":
            os._exit(72)
        release.set()

    try:
        r=await demo.run("async",base,graph,fanout,writer_factory=Gate,
                         readers_done=readers_done,counts=True,cut_sink=receive)
    finally:
        release.set()
    assert not r["counts"]["error"] and len(cuts)==2 and not r["persistence"]["complete"], (mode,r["counts"],r["persistence"])
    return r,cuts


def child(mode):
    folder=Path.cwd()
    assert folder.parent==ROOT/"build" and folder.name.startswith("rlc-")
    if mode in ("before_cut","after_cut"):
        asyncio.run(held(folder,mode,demo.rove_graph,demo.rove_fanout))
        raise AssertionError("exit hook missed")
    assert mode=="inspect"
    req=json.load(sys.stdin)
    demo.Scope(demo.BODY,req["session"],demo.READERS)
    base=folder/req["session"]
    assert base.resolve()==base
    ref=bytes.fromhex(req["ref"]) if req["ref"] else None
    print(json.dumps(stats(base,ref)))


def cold(folder,reference=None):
    before={p:p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    req=dict(session=folder.name,ref=reference.hex() if reference else None)
    p=subprocess.run(PY+["inspect"],cwd=folder.parent,input=rc.j.encode(req),
                     capture_output=True,timeout=20,check=True)
    assert before=={p:p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    return json.loads(p.stdout)


def probe_exits(base):
    result={}
    for mode,code in (("before_cut",71),("after_cut",72)):
        before=set(base.iterdir())
        p=subprocess.run(PY+[mode],cwd=base,capture_output=True,timeout=25)
        assert p.returncode==code,p.stderr[:200]
        root,=set(base.iterdir())-before
        read=cold(root)
        assert read["joined"] is None and not (root/"archive.rn1").exists()
        if code==71:
            assert read["local"]=="missing" and read["offered"] is None
        else:
            slot=read["offered"]["readers"]["ordinary"]
            assert slot["pending"]==4 and slot["rejected"]==7 and slot["confirmed"]==0
        result[mode]=dict(exit=code,read=read)
    return result


def variations(base,root,cuts):
    first,final=cuts
    raw=first+final
    out={}
    variants={"missing":None,"restored_prefix":first,"truncated":raw[:-3],
              "damaged":raw[:-4]+b"!!!\n","repeated":raw+final,"wrong_scope":raw}
    for name,contents in variants.items():
        parent=base/name
        folder=parent/("0"*32 if name=="wrong_scope" else root.name)
        folder.mkdir(parents=True)
        for p in root.rglob("*"):
            if p.is_file() and p.name!="counts":
                dst=folder/p.relative_to(root)
                dst.parent.mkdir(exist_ok=True)
                put(dst,p.read_bytes())
        if contents is not None:
            put(folder/"counts",contents)
        state=stats(folder)
        assert state["joined"] is None
        if name=="wrong_scope":
            assert state["local"]=="invalid" and stats(folder,final)["reference"]=="invalid"
            continue
        independent=stats(folder,final)
        assert independent["joined"]["readers"]["ordinary"]["rejected"]==7
        assert stats(folder,first)["joined"] is None
        out[name]=[state["local"],independent["reference"]]
        if name=="missing":
            assert stats(folder,first)["retainedPrefix"]["readers"]["ordinary"]["pending"]==4
    # A structurally valid, conflicting independently held cut must not override local counts.
    scope=demo.Scope(demo.BODY,root.name,demo.READERS)
    state=rc.parse(final,scope)
    state["readers"]["ordinary"]["rejected"]+=1
    other=rc.frame(scope,state,state["seal"])
    conflict=stats(root,other)
    assert conflict["reference"]=="conflict" and conflict["joined"] is None
    state["readers"]["ordinary"]["pending"]=1
    assert stats(root,rc.frame(scope,state,state["seal"]))["reference"]=="invalid"
    target=base/"journal_loss"/root.name
    target.mkdir(parents=True)
    for p in root.rglob("*"):
        if p.is_file():
            dst=target/p.relative_to(root)
            dst.parent.mkdir(exist_ok=True)
            data=p.read_bytes()
            put(dst,data[:-1] if p==root/"ordinary/marks" else data)
    damaged=stats(target,final)
    assert damaged["files"]=="unverified" and damaged["joined"] is None
    return dict(local=out,conflict="withheld",badCounters="invalid",truncatedJournal="unverified",
                crossSession="invalid")


def verify(base):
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
    args=old.rove_graph,old.rove_fanout
    normal=asyncio.run(demo.run("ordinary",base,*args))
    assert normal["values"]==EXPECTED and not (base/normal["session"]).exists()
    output={}
    for mode in ("normal","full","error"):
        if mode=="normal":
            cuts=[]
            r=asyncio.run(demo.run("async",base,*args,counts=True,cut_sink=cuts.append))
        else:
            r,cuts=asyncio.run(held(base,mode,*args))
        root=base/r["session"]
        assert r["values"]==EXPECTED and (root/"counts").read_bytes()==b"".join(cuts)
        start=perf_counter_ns()
        put(base/(mode+".snapshot"),cuts[1])
        cost=perf_counter_ns()-start
        state=cold(root,(base/(mode+".snapshot")).read_bytes())
        assert state["reference"]=="matching_pair" and state["files"]=="matched_cut"
        counts=state["joined"]["readers"]
        assert counts["humidity"]["terminal"]=="revoked" and counts["humidity"]["lastAck"]==1
        assert counts["ordinary"]["rejected"]==(7 if mode=="full" else 0)
        assert counts["ordinary"]["unknown"]==(10 if mode=="error" else 0)
        assert counts["ordinary"]["confirmed"]==dict(normal=4,full=1,error=0)[mode]
        raw=(root/"archive.rn1").read_bytes()
        assert raw==(mcp.ROOT/"room.rn1").read_bytes()
        archive=old.history(root/"archive.rn1",expected_sha256=demo.BODY)
        assert len(archive)==9
        scope=prior.Scope(demo.BODY,root.name,demo.READERS)
        for name,kind in demo.READERS:
            view=prior.query(raw,scope,name,snapshot=prior.Snapshot.read(root/name))
            confirmed=sum(x["local"]["processing"]=="confirmed" for x in view["rows"])
            assert confirmed==counts[name]["confirmed"]
            page,cov=mcp_query(mcp,"room","temperature" if kind==1 else "humidity")
            assert cov["fileSha256"]==view["archive"]["file"]
            assert [r["value"] for r in page["rows"]]==[r["value"] for r in archive if r["kind"]==kind]
        output[mode]=dict(reader=counts["ordinary"],humidity=counts["humidity"],
                          log=r["counts"]["cost"],copyBytes=len(cuts[1]),copyCreateNs=cost,
                          totalStored=sum(p.stat().st_size for p in root.rglob("*") if p.is_file()))
        if mode=="full":
            output["variations"]=variations(base,root,cuts)
    return dict(platform=sys.platform,python=sys.version.split()[0],runs=output,
                exits=probe_exits(base),sdk=V1,mcp=MCP,evidence=PIN)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if len(sys.argv)>1:
        child(sys.argv[1])
    else:
        with tempfile.TemporaryDirectory(dir=ROOT/"build",prefix="rlc-") as tmp:
            print(json.dumps(verify(Path(tmp)),separators=(",",":")))
