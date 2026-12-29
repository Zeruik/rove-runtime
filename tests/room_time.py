# SPDX-License-Identifier: MIT
"""Offline RCT1 consumer and counterexamples. Run with -I -B -S."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import tempfile
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.mcp_bundle import fixture
from tools.room_time import Archive, Clock, Mapping, MS, replay
from tools.rove_node import history

RAW = fixture(True)
SESSION, SCOPE = uuid4().hex, uuid4().hex
ARCHIVE = Archive(RAW, SESSION, SCOPE)


def boundaries():
    m = Mapping(ARCHIVE.replay)
    p = ARCHIVE.packet(1, 1, 0)
    def decide(mapping=m, at=3_250_000, issue=4*MS, packet=p):
        return Clock(ARCHIVE).decide(packet, mapping, at, issue, hints=True)
    for bad in (None, replace(m, trusted=False), replace(m, replay=b"x"*16),
                replace(m, error=-1), replace(m, generation=2)):
        assert decide(bad)["status"] == "mapping_unknown"
    assert decide(replace(m, stop=MS))["status"] == "outside_mapping"
    assert decide(replace(m, stop=10*MS))["status"] == "target_unknown"
    assert decide(packet=ARCHIVE.packet(1, 2, 0))["status"] == "wrong_owner"
    assert decide(at=None)["status"] == "visibility_unknown"
    assert decide(at=4*MS+1)["status"] == "visibility_unknown"
    assert decide(at=2*MS)["status"] == "inconsistent"
    assert decide(at=3_199_999)["status"] == "order_uncertain"
    assert decide(at=3_200_000)["hint"]
    assert decide(issue=9_799_999)["hint"]
    assert decide(issue=9_800_000)["status"] == "age_uncertain"
    assert decide(issue=10_200_000)["status"] == "expired"
    assert decide(replace(m, error=0), issue=9_800_000)["hint"]
    for action in ("expiry", "rollback", "revoke"):
        c = Clock(ARCHIVE)
        e = c.decide(p, m, 3_250_000, 4*MS, hints=True)
        assert c.display(1, 14*MS-1) == e["hint"]
        now = {"expiry":14*MS, "rollback":5*MS, "revoke":14*MS-1}[action]
        assert c.display(1, now, revoked=action=="revoke") is None
        assert c.display(1, 14*MS-1) is None
        assert c.decide(p, m, 3_250_000, 15*MS, hints=True)["status"] == "duplicate"
    assert c.decide(ARCHIVE.packet(1, 1, 2), m, 13_250_000, 13*MS)["status"] == "clock_reset"
    try:
        replay(RAW, SESSION, SCOPE, hints=True)
    except ValueError:
        pass
    else:
        raise AssertionError("implicit hints")


def verify(data, hints):
    report = json.loads(data)
    assert report["schema"] == "RCT1" and report["mapping"]["replay"] == SCOPE
    events = report["events"]
    assert len(events) == 9
    expected = ["eligible"]*9
    expected[4:6] = ["cancelled_unknown", "visibility_unknown"]
    assert [e["status"] for e in events] == expected
    assert [i for i,e in enumerate(events) if e["sourceExpiredAtVisibility"]] == [5]
    assert events[5]["readerVisible"] is None and events[5]["readerVisibleAfterReplay"] == 40_250_000
    assert [i for i,e in enumerate(events) if e["hostClassifiedAck"] is None] == [2,4]
    assert [i for i,e in enumerate(events) if e["hint"]] == ([0,1,2,3,6] if hints else [])
    last = -1
    for i,e in enumerate(events):
        assert bytes.fromhex(e["packet"]) == ARCHIVE.packet(1, 1, i)
        assert e["hostRead"] >= last
        last = e["hostRead"]
        if e["hostClassifiedAck"] is not None:
            assert e["hostClassifiedAck"] >= last
            last = e["hostClassifiedAck"]
        if e["hint"]:
            assert e["visibleBounds"][1] <= e["readerVisible"] <= e["issue"]
            assert e["hint"]["estimate"] == ARCHIVE.rows[i][-1]
            result = e["settlement"]
            if i == 1:
                assert result == {"state":"cancelled_unknown"}
            else:
                assert result["residual"] == 100 and result["at"] > e["issue"]
                assert result["state"] == ("expired_history" if i == 3 else "history")


def main():
    if not __debug__:
        raise RuntimeError("assertions required")
    boundaries()
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as root:
        for run in range(5):
            for mode in ([0,1,2] if run%2 == 0 else [2,1,0]):
                folder = Path(root)/f"{run}-{mode}"
                folder.mkdir()
                start, cpu = time.perf_counter_ns(), time.process_time_ns()
                raw = folder/"archive.rn1"
                raw.write_bytes(RAW)
                rows, data = replay(raw.read_bytes(), SESSION, SCOPE, evidence=mode>0, hints=mode==2)
                if mode:
                    side = folder/"evidence.json"
                    side.write_bytes(data)
                    verify(side.read_bytes(), mode==2)
                else:
                    assert data == b""
                saved = raw.read_bytes()
                assert saved == RAW and len(list(history(saved.splitlines(keepends=True)))) == 9
                assert tuple(rows) == ARCHIVE.rows
                total = sum(p.stat().st_size for p in folder.iterdir())
                cpu = time.process_time_ns()-cpu
                elapsed = time.perf_counter_ns()-start
                assert total == 389+len(data)
                print(json.dumps(dict(platform=sys.platform, run=run, mode=mode, rows=9,
                                      stored=total, logicalIO=2*total+389, cpuNs=cpu,
                                      wallNs=elapsed), separators=(",", ":")))


if __name__ == "__main__":
    main()
