# SPDX-License-Identifier: MIT
"""Check the fixed local-reader experiment against the prior 19 native summaries."""
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[1]/"evidence"


def require(value,reason):
    if not value:
        raise ValueError(reason)


def load(name):
    result={}
    for line in (ROOT/name).read_bytes().splitlines():
        row=json.loads(line)
        key=row["distro"],row["kind"]
        require(key not in result,"duplicate")
        if name=="room-read-cut.jsonl":
            require(row["revision"]=="ef4fa2fb877851e0065a3d1d440202688120a3f9"
                    and row["run"]==52486417367 and row["job"]==162373491932,"run")
        for k in ("revision","run","job"):
            del row[k]
        if row["kind"]=="RoomSpan":
            require(row["exit_observed_ns"]<row["join_ns"]<row["match_ns"]
                    <row["release_ns"]<=row["post_ns"][0]<row["end_ns"],"span order")
            for begin,end in row["publish_ns"].values():
                require(row["join_ns"]-end>500000000 and row["end_ns"]-begin<60000000000,"span")
            for key2,events in row["callbacks"].items():
                require(all((t<row["release_ns"])==(i<6) for i,t in events),"callback phase")
                row["callbacks"][key2]=[i for i,t in events]
            row={k:v for k,v in row.items() if not k.endswith("_ns") or k=="span_ns"}
        result[key]=row
    return result


if __name__=="__main__":
    before=load("room-binding.jsonl")
    after=load("room-read-cut.jsonl")
    for distro in ("humble","jazzy"):
        cut=after.pop((distro,"RoomReadCut"))
        require(cut["current"] is False and cut["originalProcessing"]=="unknown"
                and cut["archive"]==before[distro,"RoomBinding"]["archive"],"scope")
        expected=[]
        for epoch,early,held in ((1,"A","B"),(2,"B","A")):
            expected.append(dict(epoch=epoch,started=2,completed=early,rows=12,revoked=held,
                                 revokedRows=0,receipts={early:"history" if epoch==1 else "unknown",
                                                        held:"revoked"},inactiveDenied=2,
                                 staleDenied=[] if epoch==1 else ["A","B"],joined=2,
                                 duplicateDenied=True,retry=False))
        require(cut["rounds"]==expected,distro)
    require(len(before)==19 and before==after,"prior behavior")
    print("Two reader schedules per distro, 19 prior behaviors retained")
