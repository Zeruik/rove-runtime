# SPDX-License-Identifier: MIT
"""Local acceptance harness. Fixed compiled verifier and synthetic example only."""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
VERIFY = ROOT/("verify.exe" if sys.platform=="win32" else "verify")
PY = [sys.executable, "-I", "-B", "-S", str(ROOT/"examples"/"room_lifecycle.py")]


def demo(*flags):
    return subprocess.run(PY+list(flags), check=True, stdout=subprocess.PIPE,
                          timeout=12).stdout.replace(b"\r\n",b"\n")


def verify(data, expected):
    result = subprocess.run([str(VERIFY)], input=data, stdout=subprocess.PIPE, timeout=5)
    if result.returncode != expected:
        raise AssertionError((expected,result.returncode))
    return result.stdout.strip()


if __name__ == "__main__":
    if not __debug__ or not VERIFY.is_file() or VERIFY.resolve()!=VERIFY:
        raise RuntimeError("compile fixed verifier and enable checks")
    ordinary = demo("--trace")
    trace = demo("--receipts","--exercise","--trace")
    assert verify(ordinary,0) == b"RSL1 consistent receipts=0 unknownTickets=0"
    assert verify(trace,0) == b"RSL1 consistent receipts=1 unknownTickets=2"
    assert b" 1 1 stale 2\n" in trace and b" 2 1 inactive 2\n" in trace
    assert b" 1 2 expired 4\n" in trace and b" 1 2 close 6\n" in trace
    check = trace.splitlines(keepends=True)
    wrong = ordinary.splitlines()[0].split()[1]
    assert wrong != check[0].split()[1]
    cases = [
        (trace.replace(b" stale ",b" confirmed "),5),
        (trace.replace(b" inactive ",b" confirmed "),5),
        (trace.replace(b" duplicate ",b" confirmed "),5),
        (trace.replace(b" 2 reconnect ",b" 3 reconnect "),6),
        (trace.replace(b" 2 expired 4",b" 2 expired 5"),6),
        (trace.replace(b" 2 close 6",b" 2 close 5"),6),
        (check[0]+wrong+check[1][32:]+b"".join(check[2:]),4),
        (trace[:-5],8), (trace+b"extra\n",3), (trace.replace(b"RSL1",b"RSL2"),2)]
    for data, code in cases:
        assert data!=trace
        verify(data,code)
    print(json.dumps(dict(platform=sys.platform, ordinaryTraceBytes=len(ordinary),
                          exerciseTraceBytes=len(trace), normalized="LF", rejected=len(cases),
                          unknownTickets=2, automaticRetry=False),separators=(",",":")))
