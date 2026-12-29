# SPDX-License-Identifier: MIT
"""RNP1 bounded local client. Compile the trusted example as profile in kit root."""
import asyncio
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
if (ROOT/"rove_observation").is_dir():
    from rove_observation import rove_node as rn
else:
    from tools import rove_node as rn

EXE=ROOT/("profile.exe" if sys.platform=="win32" else "profile")


async def report(child):
    line=await asyncio.wait_for(child.stdout.readline(),5)
    if not line.endswith(b"\n"):
        raise EOFError("outcome unknown")
    result=json.loads(line)
    if result.get("schema")!="RNP1":
        raise ValueError("protocol")
    return result


async def exchange(child,text):
    child.stdin.write(text.encode("ascii")+b"\n")
    await asyncio.wait_for(child.stdin.drain(),5)
    return await report(child)


async def lesson():
    if EXE.resolve()!=EXE or not EXE.is_file():
        raise ValueError("compile profile in kit root")
    child=await asyncio.create_subprocess_exec(str(EXE),stdin=asyncio.subprocess.PIPE,
                                               stdout=asyncio.subprocess.PIPE,limit=1024)
    try:
        state=await report(child)
        if state["status"]!="ready":
            raise ValueError("startup")
        print(json.dumps(state))
        session=state["session"]
        reader=rn.Node({1:rn.Intent()})
        for op in ("SET 10 8","START","STEP","STEP","PAUSE","SET 20 8",
                   "START","STEP","STEP","STEP","STEP","CLOSE"):
            rev=state["revision"]
            state=await exchange(child,f"RNP1 {session} {rev} {op}")
            if state["session"]!=session or state["status"]!="ok" or state["revision"]!=rev+1:
                raise ValueError("unconfirmed transition")
            if op=="STEP":
                event,=reader.feed((state["row"]+"\n").encode("ascii"))
                if event["event"]!=state["event"] or event["seq"]!=state["sequence"]:
                    raise ValueError("observation mismatch")
            print(json.dumps(state))
        child.stdin.close()
        if await asyncio.wait_for(child.wait(),5):
            raise ValueError("abnormal close")
    finally:
        if child.returncode is None:
            try:
                child.kill()
            except ProcessLookupError:
                pass
            await child.wait()


if __name__=="__main__":
    try:
        asyncio.run(lesson())
    except (ValueError,KeyError,OSError,EOFError,asyncio.TimeoutError) as err:
        sys.exit("RNP1 stopped. Unconfirmed results remain unknown. No retry. "+type(err).__name__)
