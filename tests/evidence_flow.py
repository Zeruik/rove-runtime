# SPDX-License-Identifier: MIT
"""Offline acceptance. Also runs inside the source kit without a checkout."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.room_evidence import BODY, READERS, lesson, rove_graph, rove_fanout
from tools import observation_evidence as api


def reject(fn):
    try:
        fn()
    except (ValueError,FileExistsError,FileNotFoundError) as exc:
        return str(exc) if isinstance(exc,ValueError) else type(exc).__name__
    raise AssertionError("unexpected success")


async def test(base, graph=rove_graph, fanout=rove_fanout):
    raw0,empty,_,baseline = await lesson(graph,fanout,False)
    raw,logs,original,values = await lesson(graph,fanout)
    assert raw0==raw and values==baseline and not any(empty.values())
    session = original["ordinary"]["binding"]["session"]
    scope = api.Scope(BODY,session,READERS)
    root = base/"evidence"
    api.save(root,raw,scope,logs)
    assert (root/"archive.rn1").read_bytes()==raw
    def contents():
        return {p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob("*") if p.is_file()}
    saved = contents()
    errors = {}
    for key,_ in READERS:
        view = api.load(root,scope,key)
        assert view["terminal"]==original[key]["terminal"]
        w = view["witness"]
        assert w["same_disk"]=="equal" and w["current"]==w["at_checkpoint"]=="unknown"
        assert not w["retry"] and view["version"]==1
        legacy = api.query(raw,scope,key)
        for row,blind in zip(view["rows"],legacy["rows"],strict=True):
            n = row["observation"]["seq"]
            assert blind["local"]["delivery"]==blind["local"]["history"]=="unknown"
            assert row["observation"]==blind["observation"]
            assert row["local"]["processing"]==original[key]["facts"][n]["processing"]
            assert row["local"]["send"]=="unknown"
    def local(key,n):
        return api.load(root,scope,key,seq=n)["rows"][0]["local"]
    assert local("ordinary",2)["delivery"]=="delivered" and local("ordinary",2)["processing"]=="unknown"
    assert local("ordinary",4)["delivery"]=="expired"
    assert local("lagging",2)["delivery"]=="gap" and local("lagging",2)["history"]=="reported"
    assert local("humidity",3)["delivery"]=="unknown"
    assert api.load(root,scope,"humidity")["terminal"]=="revoked"
    snap = api.Snapshot.read(root/"0")
    mark = api.checkpoint(snap,raw,scope.binding("ordinary"))
    ref = api.load(root,scope,"ordinary",independent=mark,replica=snap)["witness"]
    assert ref["current"]=="unknown" and ref["at_checkpoint"]=="matching_committed_events"
    # A previous valid mark can witness only its own prefix.
    first = api.Snapshot(snap.data.splitlines(keepends=True)[0],snap.marks[:36])
    old = api.checkpoint(first,raw,scope.binding("ordinary"))
    stale = api.load(root,scope,"ordinary",independent=old)["witness"]
    assert stale["independent"]=="extension_unwitnessed" and stale["current"]=="unknown"
    assert api.load(root,scope,"lagging",independent=mark)["witness"]["independent"]=="wrong_scope"
    errors["reuse"] = reject(lambda:api.save(root,raw,scope,logs))
    errors["seq"] = reject(lambda:api.load(root,scope,"ordinary",seq=True))
    errors["wrong_reader"] = reject(lambda:api.load(root,scope,"other"))
    errors["duplicate_scope"] = reject(lambda:api.Scope(BODY,session,READERS+READERS))
    for key,name in (("ordinary","duplicate"),("humidity","cancelled")):
        altered = deepcopy(logs)
        events = altered[key]
        if name=="duplicate":
            events.insert(2,events[1])
        else:
            events.append([events[-1][0],events[1][1]])
        errors[name] = reject(lambda:api.save(base/name,raw,scope,altered))
        assert not (base/name).exists()
    assert errors["duplicate"]=="unmatched_ack" and errors["cancelled"]=="already_closed"
    assert contents()==saved
    # Damaged test copies only. Keep the original and other readers intact.
    for name,target in (("future","manifest.json"),("truncated","0/events"),("missing","0/marks"),
                        ("no_local","0/progress"),("swapped","0/events"),("archive","archive.rn1")):
        folder = base/name
        for path,data in saved.items():
            if path==target:
                if name in ("missing","no_local"):
                    continue
                if name=="future":
                    data=data.replace(b'"version":1',b'"version":2')
                elif name=="swapped":
                    data=saved["1/events"]
                else:
                    data=data[:-1]
            if name=="swapped" and path=="0/marks":
                data=saved["1/marks"]
            dest=folder/path
            dest.parent.mkdir(exist_ok=True,parents=True)
            dest.write_bytes(data)
        if name=="no_local":
            w=api.load(folder,scope,"ordinary")["witness"]
            assert w["same_disk"]=="missing" and w["current"]=="unknown"
        else:
            errors[name]=reject(lambda:api.load(folder,scope,"ordinary"))
        if target.startswith("0/"):
            assert api.load(folder,scope,"lagging")==api.load(root,scope,"lagging")
    assert contents()==saved
    return dict(platform=sys.platform, baseline=baseline, lostAck=local("ordinary",2)["processing"],
                recovered=local("lagging",2)["history"], revokedTail=local("humidity",3)["delivery"],
                bytesByFile={k:len(v) for k,v in sorted(saved.items())}, stored=sum(map(len,saved.values())),
                replicaBytes=sum(len(v) for k,v in saved.items() if k.endswith(("/events","/marks"))),
                rejected=errors, retained=ref, stale=stale)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    (ROOT/"build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        print(json.dumps(asyncio.run(test(Path(tmp))),separators=(",",":")))
