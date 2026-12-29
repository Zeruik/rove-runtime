# SPDX-License-Identifier: MIT
"""Two trusted synthetic room sources. Default is memory-only observation."""
import argparse
import asyncio
from contextlib import AsyncExitStack
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import room_directory as graph
import room_flow as flow
import room_ledger as ledger
import room_stats
from room_changes import Snapshot, exchange, launch, require, watch
from room_profile import rn


async def capture(history):
    # Keep the original directory's one-owner/one-role rule in each namespace.
    rooms = {}
    async with AsyncExitStack() as stack:
        for name, age in (("A",1),("B",9)):
            proc,sid = await stack.enter_async_context(launch())
            state = await watch(proc,sid) if history else Snapshot.parse(
                await exchange(proc,f"RPE1 {sid} STATE"),sid)
            require(state.revision==0 and state.head==0,"initial")
            rooms[name] = dict(session=sid,proc=proc,age=age,revision=0,initial=state,
                               directory=graph.Directory(),entries=[],samples=[],
                               reader=rn.Node({k:rn.Intent(age=age*1000000) for k in (1,2)}))
        require(rooms["A"]["session"]!=rooms["B"]["session"],"duplicate_source")

        async def apply(room,op):
            sid,rev=room["session"],room["revision"]
            reply=await exchange(room["proc"],f"RNP1 {sid} {rev} {op}")
            require(reply["session"]==sid and reply["status"]=="ok"
                    and reply["revision"]==rev+1,"unconfirmed")
            room["revision"]+=1
            if history:
                room["entries"].append((op.split()[0],reply))
            return reply

        for room in rooms.values():
            configured=await apply(room,f'SET 10 {room["age"]}')
            require(configured["max_age_ms"]==room["age"] and configured["period_ms"]==10,"settings")
            await apply(room,"START")
        for tick in range(1,7):
            for room in rooms.values():
                pair=await apply(room,"PAIR")
                if tick==1:
                    room["live"]=await graph.register_pair(room["directory"],room["proc"],room["session"],pair)
                for kind,key in enumerate(("row","humidity_row"),1):
                    event,=room["reader"].feed((pair[key]+"\n").encode("ascii"))
                    require((event["kind"],event["seq"],event["event"])==
                            (kind,tick,pair["event"]),"sample")
                    room["samples"].append(event)
            if tick==1:
                for room in rooms.values():
                    room["first"]=room["directory"].snapshot()["nodes"]["room"]
                    require(room["first"]["within_lease"],"expired_registration")
        for room in rooms.values():
            end=await apply(room,"CLOSE")
            require(end["state"]=="closed" and end["sequence"]==6,"close")
            room["directory"].withdraw(room["live"])
    return rooms


def seal(room):
    journal=ledger.Journal(room["initial"])
    for op,reply in room["entries"]:
        journal.append(op,reply,[reply] if op=="SET" else [])
    meta=ledger.inspect(room["session"])
    require(meta["values"]==(10,room["age"]) and meta["samples"]==12,"archive")
    return room["session"],meta["pin"]


async def services(rooms,report):
    keys={name:seal(room) for name,room in rooms.items()}
    async with AsyncExitStack() as stack:
        for name,room in rooms.items():
            d=room["directory"]
            sid,pin=keys[name]
            archive=graph.register_archive(d,sid,pin)
            reader=await stack.enter_async_context(room_stats.connect(source=keys[name]))
            handle=await graph.register_stats(d,reader,archive)
            room.update(reader_service=reader,service=handle,archive=archive)
            out=report[name]
            out.update(pin=pin,stats={},sourceBytes=sum(p.stat().st_size for p in ledger.folder(sid).iterdir()))
            for index,field in enumerate(room_stats.FIELDS,2):
                ticket,initial=await reader.begin(index,field)
                require(initial["status"]=="pending","admission")
                reply=await reader.finish(ticket)
                require(reply["status"]=="result" and reply["source"]==dict(session=sid,pin=pin),"reply_unknown")
                data=reply["stats"]
                same=[s for s in room["samples"] if s["unit"]==data["unit"]]
                require(len(same)==data["count"]==6 and sum(s["value"] for s in same)==data["total"]
                        and data["late"]==sum(s["event"]=="late" for s in same),"statistics")
                out["stats"][field]=data
        for name,room in rooms.items():
            view=room["directory"].snapshot()
            require(view["edges"][0]["session"]==keys[name][0] and
                    view["nodes"]["stats"]["within_lease"],"dependency")
            report[name]["view"]=view
        a,b=rooms["A"],rooms["B"]
        exp,reply=await a["reader_service"].begin(4,"humidity",ttl_ms=1)
        require(reply["status"]=="pending","expiry_admission")
        await asyncio.sleep(.03)
        expired=await a["reader_service"].finish(exp)
        require(expired["status"]=="terminal" and expired["state"]=="expired","expiry")
        report["A"]["expiredRequest"]=expired["state"]
        a["directory"].withdraw(a["archive"])
        for name,room in rooms.items():
            report[name]["afterWithdrawal"]=room["directory"].snapshot()["nodes"]["stats"]["status"]
        require(report["A"]["afterWithdrawal"]=="dependency_unknown" and
                report["B"]["afterWithdrawal"]=="answered","isolation")
        ticket,accepted=await b["reader_service"].begin(4,"temperature")
        require(accepted["status"]=="pending","other_admission")
        result=await b["reader_service"].finish(ticket)
        require(result["status"]=="result" and result["stats"]==report["B"]["stats"]["temperature"],
                "other_query")
        report["B"]["survivingTotal"]=result["stats"]["total"]
    for name,room in rooms.items():
        d=room["directory"]
        state=d.snapshot()["nodes"]["stats"]["status"]
        if state!="expired" and room["reader_service"].process.returncode==0:
            d.withdraw(room["service"])
        report[name]["serviceAfterExit"]=d.snapshot()["nodes"]["stats"]["status"]
    return keys


def tasks(keys,report):
    for name,key in keys.items():
        print("lookup",name,"status",*key,"1",file=sys.stderr,flush=True)
        progress=[]
        def feedback(row):
            progress.append(row["done"])
            print("progress",name,row["done"],"/",row["total"],file=sys.stderr,flush=True)
            if name=="B" and row["done"]==2:
                require(flow.cancel(*key,1)["state"]=="cancel_requested","cancel_unknown")
        terminal=flow.start(*key,1,feedback=feedback)
        # Read the actual committed job through the existing CLI in a fresh process.
        raw=subprocess.check_output([sys.executable,"-I","-B","-S",HERE/"room_flow.py",
                                     "status",*key,"1"],timeout=15,stdin=subprocess.DEVNULL)
        check=json.loads(raw)
        require((check["session"],check["pin"])==key and check["goal"]==1
                and check["receipt"]=="unknown" and not check["retry"]
                and check["outcome"]==terminal["state"],"readback")
        if name=="A":
            require(check["outcome"]=="computed" and check["result"]==terminal["result"],"job")
            for field,stats in check["result"].items():
                require(all(report[name]["stats"][field][k]==v for k,v in stats.items()),"mismatch")
        else:
            require(check["outcome"]=="cancelled" and "result" not in check,"cancel_unknown")
        report[name]["job"]=dict(version=check["schema"],goal=1,progress=progress,
                                 reopened=check["outcome"],receipt=check["receipt"])


async def demo(history=False,jobs=False):
    require(not jobs or history,"jobs_require_history")
    rooms=await capture(history)
    report={}
    for name,room in rooms.items():
        samples=room["samples"]
        report[name]=dict(session=room["session"],ageMs=room["age"],first=room["first"],
                          count=len(samples),late=sum(s["event"]=="late" for s in samples),
                          firstValues=[s["value"] for s in samples[:2]])
    result=dict(rooms=report,leaseMs=5000,history=history,jobs=jobs,prediction=False,retry=False,
                unverified=["ROS 2","instant hang detection","authentication","power loss","performance parity"])
    if history:
        keys=await services(rooms,report)
        if jobs:
            await asyncio.to_thread(tasks,keys,report)
            import room_job
            result["kitDatabaseBytes"]=room_job.DB.stat().st_size
    return result


def render(result):
    lines=["Rove | two synthetic rooms | 两个合成环境", "RLD1 / RNP1 / RPE1 / RN1"]
    for name,r in result["rooms"].items():
        lines.extend(["",f'{name}  {r["session"]}  first pair / 首对 {r["first"]["status"]}',
                      f'  {r["count"]} samples / 观测   age < {r["ageMs"]} ms   late / 迟到 {r["late"]}',
                      f'  first / 首值 {r["firstValues"][0]/1000:g} °C   {r["firstValues"][1]/1000:g} %RH'])
        if "view" in r:
            service=r["view"]["nodes"]["stats"]
            lines += [f'  RQS1 {service["session"]} -> RPJ1 {name}  {r["sourceBytes"]} B',
                      f'  pin {r["pin"]}']
            for field,data in r["stats"].items():
                lines.append(f'  {field}  total {data["total"]} {data["unit"]} / {data["count"]}')
            lines.append(f'  after A withdrawal / 注销 A 后 {r["afterWithdrawal"]}')
            if "expiredRequest" in r:
                lines.append("  1 ms request TTL / 请求期限  expired")
            if "survivingTotal" in r:
                lines.append(f'  B verified again / B 再查询 {r["survivingTotal"]} mC')
            lines.append(f'  after service exit / 服务退出后 {r["serviceAfterExit"]}')
        if "job" in r:
            j=r["job"]
            lines.append(f'  RAJ1 #1 {j["progress"]}  reopened / 重开 {j["reopened"]}  receipt / 回执 {j["receipt"]}')
    lines.append("Kit DB / 整个任务库  "+(str(result["kitDatabaseBytes"])+" B" if result["jobs"] else "not used / 未使用"))
    lines.append("5 s lease / 五秒租约   prediction off / 预测关   no retry / 不重试")
    lines.append("Unverified / 未验证  "+", ".join(result["unverified"]))
    return "\n".join(lines)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("--history",action="store_true")
    p.add_argument("--jobs",action="store_true")
    p.add_argument("--json",action="store_true")
    args=p.parse_args()
    if args.jobs and not args.history:
        p.error("--jobs requires --history")
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        result=asyncio.run(demo(args.history,args.jobs))
        print(json.dumps(result) if args.json else render(result))
    except (Exception,KeyboardInterrupt) as exc:
        reason=str(exc) if type(exc) is ValueError and str(exc).isidentifier() else type(exc).__name__
        print(json.dumps(dict(status="unknown",reason=reason,retry=False)))
        sys.exit(2)
