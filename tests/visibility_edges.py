# SPDX-License-Identifier: MIT
"""Whole single-threaded renderer stall, source exit and restart, no devices."""
import json
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from visibility import AGE, Display, clock, session


def sync():
    for _ in range(8):
        if input() != "sync":
            raise RuntimeError("sync")
        print("S", clock(), flush=True)


def fixture(crash):
    sync()
    epoch = clock()
    print("O", epoch, flush=True)
    print("P t 1 0", AGE, 21, flush=True)
    if crash:
        sys.exit(7)
    start = clock()-epoch
    time.sleep(.160)  # The entire single-thread renderer process is asleep.
    finish = clock()-epoch
    print("B t", start, finish)
    print("C t")
    print('{"total_B":0}', flush=True)
    sync()


def test():
    cmd = [sys.executable, "-I", "-B", str(Path(__file__).resolve())]
    screens = []

    def remember(*args):
        screen = Display(*args)
        screens.append(screen)
        return screen

    try:
        session(cmd+["crash"], "deadline", remember)
        raise AssertionError("unexpected success after EOF")
    except EOFError:
        assert screens[0].snapshot() == (None, None)
        assert all(not thread.is_alive() for thread in screens[0].threads)
        assert not screens[0].paint("t", 2, 0, AGE, 21)
    for policy in ("owner", "deadline"):
        row = session(cmd+["stall"], policy, remember)
        assert screens[-1].snapshot() == (None, None)
        assert row["writes"][0][0] == "paint"
        low, high = row["blocks"]["t"]
        bound = max(min(b for _,b in group) for group in row["clock_ns"])
        window = [t for a,b,t,h in row["samples"] if a>max(low,AGE)+bound and b<high-10000000]
        assert window
        assert (all(window) if policy=="owner" else window[-1]==0)
        print(json.dumps(row, separators=(",",":")))
    screen = Display(clock(), "deadline")
    try:
        stamp = screen.now()
        assert screen.paint("t", 1, stamp, stamp+AGE, 20)
        assert screen.snapshot()[0][3] == 20
    finally:
        screen.close()
    assert screen.snapshot() == (None, None)
    assert not screen.paint("t", 2, 0, AGE, 21)


if __name__ == "__main__":
    if len(sys.argv)==2:
        fixture(sys.argv[1]=="crash")
    else:
        test()
