# SPDX-License-Identifier: MIT
"""Deterministic test pause at the first confirmed receipt. Local synthetic data only."""
import asyncio
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from examples import room_delivery as lesson


async def checkpoint(log):
    for _ in range(500):
        if log.writer.status()["readers"]["ordinary"]["confirmed"]==1:
            break
        await asyncio.sleep(.01)
    else:
        raise ValueError("no_confirmation")
    print(log.scope.session,flush=True)
    if sys.argv[1:]==["--interrupt"]:
        os._exit(74)
    if await asyncio.to_thread(input)!="continue":
        raise ValueError("cancelled")


if __name__=="__main__":
    print(asyncio.run(lesson.run(True,checkpoint=checkpoint))["session"])
