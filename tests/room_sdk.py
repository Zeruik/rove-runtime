# SPDX-License-Identifier: MIT
"""Local independent source-package acceptance. No network, package installs or external data."""
import json
from hashlib import sha256
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import shutil

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from observation_package import unpack,compile_example,V1,run
from evidence_cli import PIN
from tools import room_bundle
from tools.audit import check_text

PY=[sys.executable,"-I","-B","-S"]
WIN=sys.platform=="win32"
NATIVE=WIN or bool(shutil.which("node"))


def prepare(kit):
    exe=compile_example(kit,"room","room_observe")
    if exe.parent!=kit:
        shutil.copyfile(exe,kit/exe.name)
    if not NATIVE:
        (kit/"room_peer.js").write_bytes((ROOT/"tests/room_peer.js").read_bytes())
    return ["node","examples/room_progress.js"] if NATIVE else ["node.exe","room_peer.js"]


def accept(base):
    data=room_bundle.build()
    digest=sha256(data).hexdigest()
    assert digest=="a4b39f767a0b2b1243bb7770f445c675ea09f6c48dc1a4b4d6aa0e2891142367"
    kit=base/"kit"
    unpack(ROOT/"build"/("room-"+digest+".zip"),digest,kit)
    unpack(ROOT/"build/obs-release/final.zip",V1,base/"previous")
    unpack(ROOT/"build/evidence-kit/rove-observation-evidence-v1-dev.zip",PIN,base/"prior")
    component=json.loads((kit/"SBOM.cdx.json").read_bytes())["metadata"]["component"]
    assert component["version"]=="1.0.0-preview.2" and component["author"]=="TechABJ"
    assert component["licenses"]==[{"license":{"id":"MIT"}}]
    for name in ("README.md","NOTICE"):
        assert component["version"] in (kit/name).read_text(encoding="utf8")
    for path in kit.rglob("*"):
        if path.is_file():
            check_text(path.relative_to(kit).as_posix(),path.read_text(encoding="utf8"))
    for path in (base/"previous").rglob("*"):
        if path.is_file() and path.name not in ("README.md","NOTICE","SBOM.cdx.json","SHA256SUMS"):
            assert path.read_bytes()==(kit/path.relative_to(base/"previous")).read_bytes()
    sys.path[:0]=[str(base/"previous"),str(base)]
    import rove_observation as old
    from prior.tools import observation_evidence as prev
    assert base/"previous" in Path(old.__file__).parents and base/"prior" in Path(prev.__file__).parents
    node=prepare(kit)
    root=kit/"build/room-sdk"
    cli=PY+["examples/room_delivery.py"]
    def ask(mode,sid):
        return json.loads(run(node+[mode,sid],cwd=kit))

    runs=[]
    expected=dict(ordinary=[21000,21100,21200,21400,21500],humidity=[45000],lagging=[])
    for enabled in (False,True,True,False,False,True):
        r=json.loads(run(cli+(["--evidence"] if enabled else []),cwd=kit))
        sid=r["session"]
        folder=root/sid
        path=folder/"archive.rn1" if enabled else root/(sid+".rn1")
        raw=path.read_bytes()
        assert sha256(raw).hexdigest()=="820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
        body=raw.splitlines()[-1][4:].decode()
        assert len(old.history(path,expected_sha256=body))==9 and r["values"]==expected,r
        runs.append(dict(enabled=enabled,**{k:r[k] for k in ("readerNs","wallNs","pythonCpuNs","bytes")}))
        if not enabled:
            assert not folder.exists() and r["persistence"] is None and r["bytes"]==389
            continue
        assert r["persistence"]["complete"],r
        before={p:p.read_bytes() for p in folder.rglob("*") if p.is_file()}
        state=ask("closed",sid)
        scope=prev.Scope(body,sid,(("ordinary",1),("lagging",1),("humidity",2)))
        for slot,_ in scope.readers:
            v=state[slot]
            assert v["files"]=="matched_cut" and v["joined"]["rejected"]==v["joined"]["unknown"]==0
            view=prev.query(raw,scope,slot,snapshot=prev.Snapshot.read(folder/slot))
            assert v["prefix"]["phase"]==view["terminal"]
            assert sum(x["local"]["processing"]=="confirmed" for x in view["rows"])==v["joined"]["confirmed"]
        normal=state["ordinary"]["prefix"]
        assert (normal["confirmed"],normal["unknown_processing"],normal["expired"])==(4,1,1)
        assert state["lagging"]["prefix"]["gaps"]==6
        assert state["humidity"]["joined"]["terminal"]=="revoked" and state["humidity"]["joined"]["lastAck"]==1
        assert before=={p:p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    # Reopen a truncated counter pair in a disposable test copy.
    last=folder/"counts"
    with last.open("r+b") as stream:
        stream.truncate(len(before[last])-1)
    truncated=ask("closed",sid)["ordinary"]
    assert truncated["joined"] is None and truncated["local"]=="invalid" and truncated["offered"]
    pause=PY+["tests/room_pause.py"]
    with sp.Popen(pause,cwd=kit,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE) as child:
        try:
            sid=child.stdout.readline().strip().decode()
            assert sid,child.stderr.read()
            live=ask("live",sid)["ordinary"]
            assert live["prefix"]["confirmed"]==1 and live["joined"] is None
        finally:
            out,err=child.communicate(b"continue\n",timeout=25)
        assert child.returncode==0 and out.strip().decode()==sid,err
    reopened=ask("closed",sid)["ordinary"]
    assert reopened["files"]=="matched_cut" and reopened["joined"]["confirmed"]>=1
    crash=sp.run(pause+["--interrupt"],cwd=kit,capture_output=True,timeout=25)
    assert crash.returncode==74,crash.stderr
    failed=ask("closed",crash.stdout.strip().decode())["ordinary"]
    assert failed["prefix"]["confirmed"]==1 and failed["local"]=="missing" and failed["joined"] is None
    run(PY+["examples/room_progress.py","live",".."],cwd=kit,reject=True)
    return dict(platform=sys.platform,python=sys.version.split()[0],node=run([node[0],"--version"],cwd=kit).decode().strip(),
                peer="native" if NATIVE else "Windows Node to WSL",kit=digest,size=len(data),
                sdk=V1,evidence=PIN,runs=runs,archive=len(raw),confirmed=4,expired=1,unknownProcessing=1,
                gaps=6,revokedLast=1,truncated=truncated["local"],liveConfirmed=1,
                resumedConfirmed=reopened["joined"]["confirmed"],interrupt=74,coldConfirmed=1,coldJoined=None)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT/"build",prefix="room-sdk-") as temp:
        print(json.dumps(accept(Path(temp)),separators=(",",":")))
