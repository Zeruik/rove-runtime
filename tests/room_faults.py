# SPDX-License-Identifier: MIT
"""Read the exact same kit under controlled local storage faults. No production fault switches."""
import asyncio
import json
from pathlib import Path
import sys
import tempfile
import threading
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
from observation_package import unpack,compile_example,run

PIN="daab7fa35a4c3b31dd53c1dfe9f5f9d0fbe502d4a28085cc62dd579d8baa641f"


def verify(folder):
    kit=folder/"kit"
    unpack(ROOT/"build"/("room-"+PIN+".zip"),PIN,kit)
    compile_example(kit,"room","room_observe")
    sys.path.insert(0,str(kit))
    from examples import room_delivery as demo
    rd=demo.rd
    assert kit in Path(rd.__file__).parents
    node=["node","examples/room_progress.js"] if sys.platform=="win32" else ["node.exe","room_peer.js"]
    if sys.platform!="win32":
        (kit/"room_peer.js").write_bytes((ROOT/"tests/room_peer.js").read_bytes())
    out={}
    for mode in ("quota","io","first_missing","last_partial"):
        release=threading.Event()
        sessions=[]
        class Interrupted(rd.live.Progress):
            def _store(self,frame):
                if mode=="io" and self._view.binding[2]=="ordinary" and self._view.revision==1:
                    rd.live.j.sync(self._data,frame)
                    raise OSError("injected")
                super()._store(frame)

        class Held(rd.AsyncEvidence):
            def _open(self,binding,path):
                if not release.wait(10):
                    raise TimeoutError("test barrier")
                return Interrupted(binding,path)

        class InterruptedCuts(rd.cuts.Cuts):
            def offered(self,status):
                sessions.append(self.scope.session)
                row=status["readers"]["ordinary"]
                assert not release.is_set() and row["committed"]==0
                assert row["pending"]==(4 if mode=="quota" else 11)
                release.set()
                if mode=="first_missing":
                    raise OSError("before create")
                return super().offered(status)

            def _write(self,f,data):
                if mode=="last_partial" and self.cost:
                    rd.live.j.sync(f,data[:-1])
                    raise OSError("incomplete")
                super()._write(f,data)

        with patch.object(rd,"AsyncEvidence",Held),patch.object(rd.cuts,"Cuts",InterruptedCuts):
            try:
                r=asyncio.run(demo.run(True,capacity=4 if mode=="quota" else 16))
                assert mode in ("quota","io") and not r["persistence"]["complete"]
                assert r["values"]==dict(ordinary=[21000,21100,21200,21400,21500],humidity=[45000],lagging=[])
            except OSError:
                assert mode in ("first_missing","last_partial")
            finally:
                release.set()
        sid,=sessions
        root=rd.BASE/sid
        files={p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert len(files[root/"archive.rn1"])==389
        query=json.loads(run(node+["closed",sid],cwd=kit))
        assert files=={p:p.read_bytes() for p in root.rglob("*") if p.is_file()}
        assert query["humidity"]["prefix"]["phase"]=="revoked"
        row=query["ordinary"]
        final=row["joined"]
        if mode=="quota":
            assert final["rejected"]==7 and final["confirmed"]==1 and final["stop"]=="full"
        elif mode=="io":
            assert final["unknown"]==10 and final["confirmed"]==0 and row["trailing"]>0
        else:
            assert final is None and row["prefix"]["confirmed"]==4
            assert (row["offered"] is None)==(mode=="first_missing")
            assert row["local"]==("missing" if mode=="first_missing" else "invalid")
        out[mode]=dict(local=row["local"],joined=final,confirmed=row["prefix"]["confirmed"],
                       stored=sum(map(len,files.values())),trailing=row["trailing"],retry=row["retry"])
    return dict(platform=sys.platform,kit=PIN,results=out)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT/"build",prefix="room-faults-") as folder:
        print(json.dumps(verify(Path(folder)),separators=(",",":")))
