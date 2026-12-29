# SPDX-License-Identifier: MIT
"""Second reader. No clock policy imported into the verification function."""
import json
from pathlib import Path
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.room_envelope import Archive, require
from tools.mcp_bundle import fixture


def inspect(archive, data):
    require(type(data) is bytes and 0 < len(data) <= 8192, "size")
    report = json.loads(data)
    require(data == (json.dumps(report, sort_keys=True, separators=(",", ":"))+"\n").encode(), "encoding")
    require(report["schema"] == "RCT1" and report["source"] == "sim_ns"
            and report["reader"] == "reader_sim_ns" and report["host"] == "perf_counter_ns_relative", "domain")
    require(report["mapping"] == dict(replay=archive.replay.hex(), generation=1, offset=2000000,
            error=200000, start=0, stop=60000000, trusted=True), "map")
    events = report["events"]
    require(len(events) == 9, "length")
    last = -1
    for i, e in enumerate(events):
        require(e["packet"] == archive.packet(1, 1, i).hex(), "scope")
        r = archive.decode(bytes.fromhex(e["packet"]))
        t = r.capture
        issue = t+4000000
        seen = None if i == 4 else r.visible+2250000
        state = {4:"cancelled_unknown", 5:"visibility_unknown"}.get(i, "eligible")
        require(e["issue"] == issue and e["status"] == state and
                e["readerVisibleAfterReplay"] == seen and
                e["readerVisible"] == (seen if state == "eligible" else None), "visibility")
        require(e["sourceExpiredAtVisibility"] is (i == 5), "age")
        for field, tick in (("captureBounds", t), ("visibleBounds", r.visible)):
            expected = [tick+1800000, tick+2200000] if state == "eligible" else None
            require(e[field] == expected, "bounds")
        read, ack = e["hostRead"], e["hostClassifiedAck"]
        require(type(read) is int and read >= last and read >= 0, "host")
        require(ack is None if i in (2,4) else type(ack) is int and ack >= read, "ack")
        last = read if ack is None else ack
        if i not in (0,1,2,3,6):
            require(e["hint"] is None and "settlement" not in e, "extra hint")
            continue
        target = t + (10000000 if r.kind == 1 else 20000000)
        require(e["hint"] == dict(model="hold-v1", targetBounds=[target+1800000,target+2200000],
                estimate=r.value, expiry=target+4000000, confidence=None), "hint")
        if i == 1:
            require(e["settlement"] == dict(state="cancelled_unknown"), "cancel")
        else:
            next_row = archive.rows[{0:2,2:3,3:5,6:8}[i]]
            require(e["settlement"] == dict(state="expired_history" if i == 3 else "history",
                    at=next_row[3]+2250000, sequence=r.sequence+1,
                    residual=next_row[4]-r.value), "settlement")


if __name__ == "__main__":
    from tools.room_time import replay
    raw, s, scope = fixture(True), uuid4().hex, uuid4().hex
    a = Archive(raw, s, scope)
    _, data = replay(raw, s, scope, evidence=True, hints=True)
    inspect(a, data)
    cases = [data[:-10], data.replace(b"RCT1", b"RCT2"), data.replace(b"200000,", b"100000,"),
             data.replace(b"reader_sim_ns", b"sim_ns"), data.replace(b"expired_history", b"history"),
             data.replace(b'"hostClassifiedAck":null', b'"hostClassifiedAck":0'),
             data.replace(b'"estimate":21000', b'"estimate":21100'),
             data.replace(b"visibility_unknown", b"eligible")]
    for damaged in cases:
        try:
            inspect(a, damaged)
        except ValueError:
            continue
        raise AssertionError("inconsistent report accepted")
    print(sys.platform, "fixed opt-in replay accepted, 8 inconsistent reports rejected")
