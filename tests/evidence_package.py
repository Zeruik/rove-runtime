# SPDX-License-Identifier: MIT
"""Offline maintainer acceptance. Keep the candidate and frozen kits in separate roots."""
import asyncio
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tests"))
sys.path.insert(0,str(ROOT/"tools"))
from observation_package import unpack, V1
from evidence_bundle import TARGET, build
from audit import check_text

MCP = "8ecc93919291963bf9bcd9ba1cd8c509a2a3a62c9de4712ee9cef3805fbe05af"


def reuse():
    receipt = {}
    for name,digest,count in (
        ("receipt-witness","01009a07c3fc84dd49896f0a30b778c0f0bc8f03a5ce0c344787c689d7766cf1",20),
        ("receipt-restart","84b2b3c85c4b1384df6ab61fa706aa75acf40f4bd2c4452355a77d0550a5431a",7)):
        data = (ROOT/"evidence"/(name+".jsonl")).read_bytes().replace(b"\r\n",b"\n")
        assert sha256(data).hexdigest()==digest
        rows = [json.loads(line) for line in data.splitlines()]
        assert {r["platform"] for r in rows}=={"win32","linux"}
        assert all(len(r["cases"])==count for r in rows)
        receipt[name]=count
    return receipt


def mcp_query(mcp,alias,kind):
    messages = [
        dict(id=1,method="initialize",params=dict(protocolVersion="2025-11-25",capabilities={},
             clientInfo=dict(name="offline",version="1"))),
        dict(method="notifications/initialized"),
        dict(id=2,method="tools/call",params=dict(name="rove_observations",arguments=dict(kind=kind))),
        dict(id=3,method="tools/call",params=dict(name="rove_coverage",arguments=dict(kind=kind))),
        dict(id=4,method="tools/call",params=dict(name="rove_coverage",arguments=dict(kind=kind,path="extra")))]
    frames = "".join(json.dumps(dict(m,jsonrpc="2.0"))+"\n" for m in messages)
    replies = []
    mcp.Server(mcp.snapshot(alias),replies.append).run(io.BytesIO(frames.encode()))
    assert [r["id"] for r in replies]==[1,2,3,4] and replies[-1]["result"]["isError"]
    page,coverage = [r["result"]["structuredContent"] for r in replies[1:3]]
    for obj in (page,coverage):
        assert all(obj[k]=="unknown" for k in
                   ("readerGaps","readerExpiry","historicalRecovery","callbackOutcome"))
    return page,coverage


def accept(base):
    kit,sdk,lab = (base/x for x in ("交付 evidence","SDK","MCP"))
    blob = build()
    assert TARGET.read_bytes()==blob
    kit_hash = sha256(blob).hexdigest()
    unpack(TARGET,kit_hash,kit)
    unpack(ROOT/"build/obs-release/final.zip",V1,sdk)
    unpack(ROOT/"build/mcp-kit/rove-history-mcp-lab.zip",MCP,lab)
    def files():
        return {p:p.read_bytes() for root in (kit,sdk,lab) for p in root.rglob("*") if p.is_file()}
    before=files()
    for p,data in before.items():
        if kit in p.parents:
            check_text(p.relative_to(kit).as_posix(),data.decode())
    assert before[kit/"LICENSE"]==before[sdk/"LICENSE"]==before[lab/"LICENSE"]
    meta=json.loads(before[kit/"SBOM.cdx.json"])["metadata"]["component"]
    assert meta["author"]=="TechABJ" and meta["licenses"]==[dict(license=dict(id="MIT"))]
    sys.path[:0]=[str(kit/"tests"),str(kit),str(sdk),str(lab/"tools")]
    import evidence_flow as flow
    import rove_observation as old
    import observation_mcp as mcp
    assert Path(flow.api.__file__).parent==kit/"tools"
    assert Path(old.__file__).parent==sdk/"rove_observation"
    assert Path(mcp.rn.__file__).parent==lab/"tools"
    # Exercise the extracted kit alone and repeat the join with the actual frozen reader.
    for label,graph,fanout in (("standalone",flow.rove_graph,flow.rove_fanout),
                               ("legacy",old.rove_graph,old.rove_fanout)):
        assert (kit if label=="standalone" else sdk) in Path(graph.__file__).parents
        work=base/label
        work.mkdir()
        run=asyncio.run(flow.test(work,graph,fanout))
        if label=="standalone":
            standalone=run
        else:
            for key in ("baseline","lostAck","recovered","revokedTail","rejected","retained","stale"):
                assert standalone[key]==run[key]
            legacy_bytes=run["stored"]
    folder=base/"legacy/evidence"
    info=json.loads((folder/"manifest.json").read_bytes())
    scope=flow.api.Scope(flow.BODY,info["session"],flow.READERS)
    original=old.history(folder/"archive.rn1",expected_sha256=flow.BODY)
    assert len(original)==9 and (folder/"archive.rn1").read_bytes()==(mcp.ROOT/"room.rn1").read_bytes()
    for key,kind in flow.READERS:
        report=flow.api.load(folder,scope,key)
        page,cov=mcp_query(mcp,"room","temperature" if kind==1 else "humidity")
        assert info["file"]==page["fileSha256"]==cov["fileSha256"]
        rows=report["rows"]
        assert [r["observation"] for r in rows]==[r for r in original if r["kind"]==kind]
        assert cov["recorded"]==len(rows) and cov["missingSequences"]==[]
        for row,m in zip(rows,page["rows"],strict=True):
            o=row["observation"]
            assert (o["seq"],o["capture"],o["visible"],o["unit"],o["value"],row["sourceExpired"])==(
                m["seq"],m["captureNs"],m["visibleNs"],page["unit"],m["value"],m["expiredAtVisibility"])
    # Archive-only migration for the old H5 fixture. Batch markers stay archive-only.
    h5=mcp.ROOT/"h5.rn1"
    old_rows=old.history(h5)
    h5_scope=flow.api.Scope("655cf51caf96b925918458c039bd257a95855134f4b0ead0998e32bab1b13e29",
                            "b"*32,flow.READERS)
    assert len(old_rows)==96
    for key,kind in (("ordinary",1),("humidity",2)):
        rows=flow.api.query(h5.read_bytes(),h5_scope,key)["rows"]
        assert [r["observation"] for r in rows]==[r for r in old_rows if r["kind"]==kind]
        assert all(r["local"]["processing"]=="unknown" for r in rows)
    assert before==files()
    return dict(zip=kit_hash,zipBytes=len(blob),SDK=V1,MCP=MCP,standalone=standalone,
                sdkStored=legacy_bytes,room=9,h5=96,priorEvidenceOnly=reuse())


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        print(json.dumps(accept(Path(tmp)),separators=(",",":")))
