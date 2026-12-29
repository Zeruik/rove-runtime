# SPDX-License-Identifier: MIT
"""Local room workflow. query/run/inspect/restore use room/1, stats uses RQS1,
start/status/cancel use RAJ1. Run a subcommand with --help for its options."""
import argparse
import asyncio
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import room_cli
import room_stats

query = room_cli.query
observe = room_cli.observe
inspect = room_cli.inspect
restore = room_cli.restore


async def stats(session,pin,field,first=1,last=6):
    async with room_stats.connect(source=(session,pin)) as client:
        ticket,reply = await client.begin(1,field,first,last)
        if reply["status"]=="pending":
            reply = await client.finish(ticket)
        return reply


def start(session,pin,goal,*,feedback=None,pace_ms=0):
    import room_job
    return room_job.run(session,pin,goal,feedback=feedback,pace_ms=pace_ms)


def status(session,pin,goal):
    import room_job
    return room_job.inspect(session,pin,goal)


def cancel(session,pin,goal):
    import room_job
    return room_job.inspect(session,pin,goal,cancel=True)


def main():
    if sys.argv[1:2] in (["start"],["status"],["cancel"]):
        import room_job
        return room_job.main()
    if sys.argv[1:2] == ["stats"]:
        parser=argparse.ArgumentParser(prog="room_flow.py stats",allow_abbrev=False)
        parser.add_argument("session")
        parser.add_argument("pin")
        parser.add_argument("field",choices=room_stats.FIELDS)
        parser.add_argument("--first",type=int,default=1)
        parser.add_argument("--last",type=int,default=6)
        args=parser.parse_args(sys.argv[2:])
        data=asyncio.run(stats(**vars(args)))
        print(json.dumps(data))
        return 0 if data["status"]=="result" else 2
    if sys.argv[1:2] and sys.argv[1] in ("query","run","inspect","restore"):
        print(json.dumps(room_cli.main()))
        return 0
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    parser.print_help()
    return 0


if __name__=="__main__":
    try:
        sys.exit(main())
    except (ValueError,KeyError,OSError,TypeError,EOFError,RecursionError,asyncio.TimeoutError) as e:
        print(json.dumps(dict(status="stopped",reason=str(e) if type(e) is ValueError else type(e).__name__,
                              unconfirmed="unknown",retry=False)))
        sys.exit(2)
