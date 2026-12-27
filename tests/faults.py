#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Behavior at the process boundary, using only children spawned by this test."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from link import Channel, frame, expect


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--exe",type=Path,required=True)
    exe = p.parse_args().exe.resolve(strict=True)
    results = {}
    with tempfile.TemporaryDirectory(dir=exe.parent) as tmp:
        record = Path(tmp)/"interrupted.rvr"
        def interrupt(stdout_close):
            proc = subprocess.Popen([exe,"graph","--count","50","--pace-ms","40","--json",
                                     "--record",record],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            try:
                row = json.loads(proc.stdout.readline())
                if row["event"] != "sample":
                    raise RuntimeError("missing initial sample")
                if stdout_close:
                    proc.stdout.close()
                    code = proc.wait(timeout=8)
                    if code != 2 or record.exists():
                        raise RuntimeError(("output failure not detected",code,proc.stderr.read()[:100]))
                    results["closed_output"] = code
                else:
                    proc.send_signal(signal.SIGINT)
                    out,err = proc.communicate(timeout=8)
                    if proc.returncode != 130 or record.exists() or b'"cancelled"' not in out:
                        raise RuntimeError(("cancel failed",proc.returncode,err[:100]))
                    results["SIGINT"] = proc.returncode
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                proc.stdout.close()
                proc.stderr.close()
        interrupt(True)
        if os.name != "nt":
            interrupt(False)
        # Idle time between requests must not consume the active I/O watchdog.
        chan = Channel(exe,timeout=0.5)
        try:
            req = frame(3,1)
            expect(chan.send(req),req)
            time.sleep(0.65)
            expect(chan.send(req),req)
            report = chan.close()
            if report["status"] != "closed" or report["delivered"] != 0:
                raise RuntimeError("bad health handling")
            results["idle"] = "pass"
        finally:
            if not chan.done.is_set():
                chan.close(abort=True)
        # If the platform supports pausing our own child, verify bounded recovery.
        if os.name != "nt":
            chan = Channel(exe,timeout=0.5)
            try:
                ping = frame(3,1)
                expect(chan.send(ping),ping)
                chan.process.send_signal(signal.SIGSTOP)
                start = time.monotonic()
                try:
                    chan.send(frame(1,1))
                except (BrokenPipeError,TimeoutError):
                    elapsed = time.monotonic()-start
                    if not chan.expired or not 0.35 <= elapsed <= 5:
                        raise RuntimeError("watchdog timing")
                    results["stalled_worker"] = "watchdog"
                else:
                    raise RuntimeError("stalled child responded")
            finally:
                chan.close(abort=True)
        print(json.dumps(results))


if __name__ == "__main__":
    main()
