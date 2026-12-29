# SPDX-License-Identifier: MIT
"""Independent processes for the fixed RN1 trace. No network."""
import hashlib
import io
import json
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import time
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1]/"tools"
sys.path.insert(0, str(TOOLS))
import rove_session as session
import rove_node as rn


def faults(exe, raw, root):
    lines = raw.splitlines(True)
    assert len(lines) == 98
    cases = [(lines[:-1], session.Incomplete, "missing_end"),
             (lines[:-1]+[lines[-1][:-1]], session.Incomplete, "truncated_line"),
             ([lines[0], lines[1][:-2]], session.Incomplete, "truncated_line"),
             (lines[:-2]+lines[-1:], ValueError, "missing_frames"),
             (lines[:1]+lines[2:], ValueError, "gap, duplicate or old capture"),
             (lines+[lines[-1]], ValueError, "trailing_data"),
             ([lines[0].replace(b"60", b"61")]+lines[1:], ValueError, "unexpected_contract"),
             ([lines[0], lines[1].replace(b"20000",b"20001")]+lines[2:],
              ValueError, "checksum_mismatch")]
    for records, error, reason in cases:
        try:
            session.receive(iter(records), rn.lab(), rn.Recorder(io.BytesIO()), lambda e: None, lambda: 0)
        except error as exc:
            assert str(exc) == reason
        else:
            raise AssertionError(reason)
    # A genuine child writes every byte including the seal, then exits 7.
    child = sp.Popen
    def failed_child(args, **kwargs):
        return child([sys.executable,"-I","-B","-c",
                      "import sys;sys.stdout.buffer.write("+repr(raw)+");sys.exit(7)"], **kwargs)
    path = root/"failed.rn1"
    output = io.BytesIO()
    with patch("subprocess.Popen", failed_child):
        try:
            session.run(exe,path,rn.lab(True),output)
        except session.Incomplete as exc:
            assert str(exc) == "producer_exit"
        else:
            raise AssertionError("exit ignored")
    assert json.loads(output.getvalue().splitlines()[-1])["reason"] == "fault"
    assert not path.read_bytes().splitlines()[-1].startswith(b"END ")
    n = rn.lab(True)
    seen = []
    def consume(event):
        seen.append(event)
        if event["event"] == "hint":
            seen.append(n.revoke(1))
    result = session.receive(iter(lines), n, rn.Recorder(io.BytesIO()), consume, lambda: 0)
    assert result["counts"] == [60,30,6] and not n.pending
    assert seen[3]["event"] == "revoked"
    assert all(e["kind"] != 1 for e in seen[4:])
    assert sum(e["event"] in ("measurement","late") for e in seen) == 37
    n = rn.lab(True)
    seen = []
    def early(event):
        seen.append(event)
        if event["kind"] == 1 and event["event"] == "measurement":
            seen.append(n.revoke(1))
    stored = io.BytesIO()
    writer = rn.Recorder(stored)
    session.receive(iter(lines), n, writer, early, lambda: 0)
    writer.finish()
    assert len(list(rn.history(stored.getvalue().splitlines(True)))) == 96
    assert [e["event"] for e in seen if e["kind"] == 1] == ["measurement", "revoked"]
    assert sum(e["event"] in ("measurement","late") for e in seen[2:]) == 36
    assert not n.pending
    n = rn.lab(True)
    try:
        session.receive(iter(lines), n, rn.Recorder(io.BytesIO()), lambda e: n.close(), lambda: 0)
    except session.Incomplete as exc:
        assert str(exc) == "consumer_closed"
    else:
        raise AssertionError("closed consumer")
    return [reason for _,_,reason in cases]+["producer_exit","revoke","early_revoke","consumer_closed"]


def check(exe, root):
    raw = sp.check_output([exe,"--sealed"],stderr=sp.PIPE,timeout=15)
    old = sp.check_output([exe],stderr=sp.PIPE,timeout=15)
    assert b"".join(raw.splitlines(True)[1:-1]) == old
    checks = faults(exe,raw,root)
    runs = []
    for idx, assist in enumerate((False,True,True,False)):
        target = root/f"{idx}.rn1"
        args = [sys.executable,"-I","-B",str(TOOLS/"rove_session.py"),str(exe),str(target),"--stats"]
        start = time.perf_counter_ns()
        with sp.Popen(args+(["--assist"] if assist else []),stdout=sp.PIPE,stderr=sp.PIPE) as proc:
            first = proc.stdout.readline()
            startup = time.perf_counter_ns()-start
            remaining = proc.stdout.read()
            diag = proc.stderr.read()
            assert proc.wait(timeout=5) == 0, diag
        elapsed = time.perf_counter_ns()-start
        events = first+remaining
        rows = [json.loads(row) for row in events.splitlines()]
        seal = rows.pop()
        assert seal["state"] == "complete" and seal["counts"] == [60,30,6]
        assert seal["sha256"] == hashlib.sha256(old).hexdigest() and seal["pipe_B"] == len(raw)
        archive = target.read_bytes()
        assert len(list(rn.history(archive.splitlines(True)))) == 96
        common = [e for e in rows if e["event"] in ("measurement","late","notify")]
        if idx == 0:
            baseline = archive, common
        assert (archive, common) == baseline
        assert [sum(e["event"] == key for e in rows) for key in
                ("measurement","late","notify","correction")] == [90,6,15,55 if assist else 0]
        if assist:
            errors = [abs(e["error"]) for e in rows if e["event"] == "correction"]
            assert max(errors) == 2010 and sum(e <= 50 for e in errors) == 54
        producer_cpu, producer_peak, reader_cpu, reader_peak = diag.split()
        runs.append(dict(assist=assist,pipe_B=len(raw),archive_B=len(archive),
                         events_with_receipt_B=len(events),diagnostic_B=len(diag),
                         total_B=len(raw)+len(archive)+len(events),startup_to_first_ns=startup,
                         wall_ns=elapsed,reader_cpu_ns=int(reader_cpu),reader_peak_B=int(reader_peak),
                         producer_cpu_s=float(producer_cpu),producer_peak_B=int(producer_peak)))
    print(json.dumps(dict(platform=sys.platform,checks=checks,receipt=seal,runs=runs)))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir="build/seal") as work:
        check(Path(sys.argv[1]).resolve(),Path(work))
