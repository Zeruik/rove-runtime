# SPDX-License-Identifier: MIT
"""Private finite RRC1 lab worker. Fixed files only, no path or command requests."""
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
if (ROOT/"rove_observation").is_dir():
    from rove_observation.rove_node import decode
else:
    from tools.rove_node import decode


def check(ok):
    if not ok:
        raise ValueError("worker protocol")


def say(status,key):
    sys.stdout.buffer.write(status+b" "+key+b"\n")
    sys.stdout.buffer.flush()


def main():
    check(Path.cwd().parent==ROOT/"build"/"room-cuts")
    role,sid,epoch,cut,mode=sys.argv[1:]
    check(role in ("writer","subscriber") and epoch in ("1","2") and mode in ("0","1"))
    check(len(sid)==32 and all(c in "0123456789abcdef" for c in sid))
    check(cut in ("none","before","torn","rename","after"))
    if epoch=="2":
        check(cut=="none")
    start=1 if epoch=="1" else 6
    say(b"READY",f"{sid} {epoch}".encode())
    for n in range(start,10):
        line=sys.stdin.buffer.readline(129)
        if not line:
            return
        header=f"RRC1 {sid} {epoch} {n} ".encode()
        check(len(line)<=128 and line.startswith(header))
        raw=line[len(header):]
        row=decode(raw)
        key=header[:-1]
        fault=n==3 and cut!="none"
        if role=="writer":
            tmp=Path(f"{n}.part")
            target=Path(f"{n}.row")
            check(not target.exists())
            payload=line[:-3] if fault and cut=="torn" else line
            with tmp.open("xb") as f:
                check(f.write(payload)==len(payload))
                f.flush()
                os.fsync(f.fileno())
            if fault and cut in ("torn","before"):
                os._exit(31)
            tmp.replace(target)
            if fault and cut=="rename":
                os._exit(32)
            say(b"STORED",key)
            if fault:
                os._exit(33)
        elif row["visible"]-row["capture"]>=8000000:
            say(b"EXPIRED",key)
        else:
            say(b"ENTER",key)
            if fault:
                os._exit(37)
            # The only work here is a local conversion of a simulated scalar.
            value=row["value"]/1000
            if mode=="1":
                say(b"DONE",key+b" "+format(value,".3f").encode())
    check(not sys.stdin.buffer.read(1))


if __name__=="__main__":
    main()
