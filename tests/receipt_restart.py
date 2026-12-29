# SPDX-License-Identifier: MIT
"""Isolated process exits in a disposable synthetic RDJ1 lab. No shell or listener."""
import asyncio
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.room_receipts import BODY, Room
from tools import rove_graph, rove_fanout, receipt_journal as j
from tools.rove_node import history

MODES = ("normal","before_read","received","computed","ack_data","ack_synced","cancel")
PY = [sys.executable,"-I","-B","-S",str(Path(__file__).resolve())]


async def source(cancel):
    hub = rove_fanout.Fanout(Room(rove_graph))
    r = hub.join("desk","/room/temp","temperature/1",6)
    archive, events = BytesIO(), []
    task = hub.start(archive)
    while True:
        e = await r.read()
        events.append(e)
        if e["event"] == "end":
            break
        if cancel and e.get("seq") == 2:
            events.append(r.stop(revoke=True))
            break
    receipt = await task
    assert receipt["sha256"] == BODY
    return archive.getvalue(), (BODY,hub.session,"desk",1), events


def worker(mode):
    root = Path.cwd()
    assert root.parent == ROOT/"build" and root.name.startswith("rdj-")
    raw = (root/"room.rn1").read_bytes()
    binding = tuple(json.loads((root/"scope").read_bytes()))
    if mode in ("inspect","history"):
        sent = json.loads((root/"sent").read_bytes()) if (root/"sent").exists() else None
        state = j.recover(root,raw,binding,sent)
        if mode == "history":
            # Explicit historical read only after an expired observation in a sealed session.
            assert state["terminal"] == "end" and state["facts"][4]["delivery"] == "expired"
            row = next(r for r in history(raw.splitlines(keepends=True)) if r["kind"]==1 and r["seq"]==4)
            print(json.dumps(row))
            return
        print(json.dumps(state))
        return
    assert mode in MODES
    log = j.Writer(root,raw,binding)
    start = perf_counter_ns()
    values = []
    try:
        # A single finite transfer. Nothing is passed to the application on EOF alone.
        incoming = json.loads(sys.stdin.buffer.read(8192))
        for event in incoming:
            n = event.get("seq")
            if n == 2 and mode == "before_read":
                os._exit(71)
            log.append([perf_counter_ns()-start,event])
            if event["event"] != "observation":
                continue
            if n == 2 and mode == "received":
                os._exit(72)
            if n == 2 and mode == "cancel":
                continue
            values.append(event["row"]["value"])
            if n == 2 and mode == "computed":
                assert values == [21000,21100]
                os._exit(73)
            ack = dict(schema="RDR1",event="processed",session=binding[1],
                       reader="desk",generation=1,kind=1,seq=n)
            packet = [perf_counter_ns()-start,ack]
            if n == 2 and mode == "ack_data":
                j.sync(log.data,j.encode(packet))  # explicit fault between file barriers
                os._exit(74)
            log.append(packet)
            if n == 2 and mode == "ack_synced":
                os._exit(75)
    finally:
        log.close()
    print(json.dumps(values))


def put(path, data):
    with path.open("xb") as f:
        j.sync(f,data)


def expect_failure(fn):
    try:
        fn()
    except (ValueError,FileExistsError) as exc:
        return "exists" if isinstance(exc,FileExistsError) else str(exc)
    raise AssertionError("unexpected acceptance")


def run(mode):
    raw,binding,events = asyncio.run(source(mode=="cancel"))
    assert hashlib.sha256(raw).hexdigest() == "820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
    with tempfile.TemporaryDirectory(prefix="rdj-",dir=ROOT/"build") as folder:
        root = Path(folder)
        put(root/"room.rn1",raw)
        put(root/"scope",j.encode(binding))
        wire = j.encode(events)
        with sp.Popen(PY+[mode],cwd=root,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.PIPE) as p:
            assert p.stdin.write(wire) == len(wire)
            p.stdin.flush()
            put(root/"sent",wire)  # after local pipe write, before EOF releases the consumer
            out,err = p.communicate(timeout=15)
        assert not err and p.returncode == (0 if mode in ("normal","cancel") else 70+MODES.index(mode))
        if not p.returncode:
            assert json.loads(out) == ([21000] if mode == "cancel" else [21000,21100,21200,21400,21500])
        before = {f.name:f.read_bytes() for f in root.iterdir()}
        cold = sp.run(PY+["inspect"],cwd=root,capture_output=True,timeout=15,check=True)
        state = json.loads(cold.stdout)
        assert state == json.loads(j.encode(j.recover(root,raw,binding,events)))
        assert j.recover(root,raw,binding,None)["facts"][1]["send"] == "unknown"
        facts = state["facts"]
        assert facts["1"]["processing"] == "confirmed"
        assert facts["2"]["send"] == "pipe_write"
        assert facts["2"]["delivery"] == ("unknown" if mode=="before_read" else "delivered")
        assert facts["2"]["processing"] == ("confirmed" if mode in ("normal","ack_synced") else "unknown")
        assert bool(state["ignored_tail_bytes"]) == (mode=="ack_data")
        assert state["terminal"] == {"normal":"end","cancel":"revoked"}.get(mode,"unsealed")
        if mode != "normal":
            assert facts["3"]["delivery"] == "unknown"
        failures = dict(reopen=expect_failure(lambda:j.Writer(root,raw,binding)))
        other = (BODY,"f"*32,"desk",1)
        failures["session"] = expect_failure(lambda:j.recover(root,raw,other,events))
        assert failures == {"reopen":"exists","session":"binding_mismatch"}
        assert before == {f.name:f.read_bytes() for f in root.iterdir()}
        replay = None
        if mode == "normal":
            replay = json.loads(sp.run(PY+["history"],cwd=root,capture_output=True,timeout=15,check=True).stdout)
            assert replay["event"]=="history" and replay["value"]==21300
            assert before == {f.name:f.read_bytes() for f in root.iterdir()}
            assert facts["4"]["delivery"] == "expired" and not facts["4"]["history"]
            assert sum(f["processing"]=="confirmed" for f in facts.values()) == 5
            probes = {"byte":("events",before["events"][:-1]),
                      "frame":("events",before["events"][:before["events"].rfind(b"\n",0,-1)+1]),
                      "marker":("marks",before["marks"][:-1]),
                      "damage":("events",b"!"+before["events"][1:])}
            for name,(file,data) in probes.items():
                sub = root/name
                sub.mkdir()
                for key in ("events","marks"):
                    put(sub/key,data if file==key else before[key])
                failures[name] = expect_failure(lambda:j.recover(sub,raw,binding,events))
            # A whole marker missing is indistinguishable from no commit.
            sub = root/"prefix"
            sub.mkdir()
            put(sub/"events",before["events"])
            put(sub/"marks",before["marks"][:-j.MARK.size])
            prefix = j.recover(sub,raw,binding,events)
            assert prefix["terminal"]=="unsealed" and prefix["ignored_tail_bytes"] > 0
            failures["whole_marker"] = "unsealed_with_tail"
            # Remove two markers (end and ack 6). The readable ack must not count.
            sub = root/"no_ack"
            sub.mkdir()
            put(sub/"events",before["events"])
            put(sub/"marks",before["marks"][:-2*j.MARK.size])
            lost = j.recover(sub,raw,binding,events)
            assert lost["facts"][6]["processing"]=="unknown" and lost["ignored_tail_bytes"]>0
            failures["missing_ack_marker"] = "unknown"
            # Real new hub with identical measurements and a fresh session.
            raw2,new_binding,new_events = asyncio.run(source(False))
            assert raw2 == raw and new_binding != binding
            failures["fresh_session"] = expect_failure(lambda:j.recover(root,raw2,new_binding,new_events))
            assert failures["fresh_session"] == "binding_mismatch"
            sub = root/"new"
            sub.mkdir()
            fresh = j.Writer(sub,raw2,new_binding)
            fresh.close()
            blank = j.recover(sub,raw2,new_binding,None)
            assert all(f["processing"]=="unknown" for f in blank["facts"].values())
            # Validate the stale event separately from journal framing.
            failures["stale_event"] = expect_failure(lambda:j.report(raw2,*new_binding,[[0,events[0]]]))
            # Missing sender evidence must not manufacture a send or erase a reader ack.
            sub = root/"no_send"
            sub.mkdir()
            for name in ("events","marks"):
                put(sub/name,before[name])
            isolated = j.recover(sub,raw,binding,None)
            assert isolated["facts"][2]["processing"]=="confirmed"
            assert isolated["facts"][2]["send"]=="unknown"
            failures["without_sender"] = "send_unknown_ack_retained"
        packets = [json.loads(line) for line in before["events"].splitlines()[1:state["committed"]+1]]
        duplicate = [packets[0],packets[1],packets[1]]
        failures["duplicate"] = expect_failure(lambda:j.report(raw,*binding,duplicate))
        assert failures["duplicate"] == "unmatched_ack"
        failures["sender_ack"] = expect_failure(lambda:j.recover(root,raw,binding,[packets[1][1]]))
        assert failures["sender_ack"] == "invalid_sender"
        if mode=="cancel":
            ack = dict(packets[1][1],seq=2)
            failures["cancel_ack"] = expect_failure(lambda:j.report(raw,*binding,packets+[[packets[-1][0],ack]]))
            assert failures["cancel_ack"]=="already_closed"
            duplicate = packets+[[packets[-1][0],ack]]
        # Replay malformed, fully framed logs through cold validation too.
        sub = root/"invalid"
        sub.mkdir()
        frames = [j.header(binding)] + [j.encode(pkt) for pkt in duplicate]
        size = 0
        marks = []
        for frame in frames:
            size += len(frame)
            marks.append(j.MARK.pack(size,hashlib.sha256(frame).digest()))
        put(sub/"events",b"".join(frames))
        put(sub/"marks",b"".join(marks))
        failures["framed"] = expect_failure(lambda:j.recover(sub,raw,binding,events))
        assert failures["framed"] == ("already_closed" if mode=="cancel" else "unmatched_ack")
        assert before == {f.name:f.read_bytes() for f in root.iterdir() if f.is_file()}
        return dict(replay=replay,mode=mode, exit=p.returncode, terminal=state["terminal"], committed=state["committed"],
                    second=facts["2"], ignored=state["ignored_tail_bytes"], checks=failures,
                    files={k:len(v) for k,v in before.items()}, pipe=len(wire))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if len(sys.argv)>1:
        worker(sys.argv[1])
    else:
        print(json.dumps(dict(platform=sys.platform, cases=[run(m) for m in MODES]),separators=(",",":")))
