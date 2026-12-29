# SPDX-License-Identifier: MIT
"""Run the trusted room producer and report ordinary observations only."""
import asyncio
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if (ROOT / "rove_observation").is_dir():
    from rove_observation import Session
else:
    from tools.observation_entry import Session


async def observe(producer, archive):
    async with Session(producer) as session:
        reader = session.subscribe("lesson", "/room/temp", "temperature/1")
        session.start(archive)
        events = []
        while True:
            e = await reader.read()
            if e["event"] == "end":
                break
            events.append(e)  # six-row fixture only, never block the recorder loop
        receipt = await session.finish()
    for e in events:
        print(json.dumps(e))
    print(json.dumps(receipt))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: room_observe.py TRUSTED_PRODUCER NEW_ARCHIVE")
    try:
        asyncio.run(observe(*sys.argv[1:]))
    except FileExistsError:
        sys.exit("Archive exists. Choose a fresh file.")
    except (ValueError, OSError, asyncio.TimeoutError) as exc:
        sys.exit("No verified completion: " + (str(exc) if isinstance(exc, ValueError)
                                                else type(exc).__name__))
