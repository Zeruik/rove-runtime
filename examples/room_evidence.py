# SPDX-License-Identifier: MIT
"""Synthetic room. Ordinary by default. Opt in to save or inspect one local run."""
import argparse
import asyncio
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.room_receipts import BODY, lesson
from tools import observation_evidence as evidence, rove_graph, rove_fanout

READERS = (("ordinary",1),("lagging",1),("humidity",2))
BASE = ROOT/"build"/"room-evidence"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--save",action="store_true",help="create one new evidence directory")
    mode.add_argument("--inspect",metavar="SESSION",help="read an existing session without dispatch")
    cli.add_argument("--reader",choices=list(dict(READERS)))
    cli.add_argument("--seq",type=int)
    args = cli.parse_args()
    if args.seq is not None and not args.reader:
        cli.error("--seq requires --reader")
    if args.inspect is None and not args.save and args.reader:
        cli.error("select --save or --inspect to query reader evidence")
    if args.inspect is None:
        raw,logs,reports,values = asyncio.run(lesson(rove_graph,rove_fanout,enabled=args.save))
        if not args.save:
            return dict(mode="ordinary", values=values, archiveBytes=len(raw), evidenceSaved=False)
        session = reports["ordinary"]["binding"]["session"]
    else:
        session = args.inspect
    scope = evidence.Scope(BODY,session,READERS)
    if BASE.resolve()!=BASE:
        raise ValueError("unexpected demo directory")
    folder = BASE/session
    if args.save:
        BASE.mkdir(parents=True,exist_ok=True)
        evidence.save(folder,raw,scope,logs)
    readers = [args.reader] if args.reader else list(dict(READERS))
    return dict(session=session, readers={key:evidence.load(folder,scope,key,seq=args.seq)
                                          for key in readers})


if __name__ == "__main__":
    try:
        print(json.dumps(main(),indent=2))
    except FileNotFoundError:
        sys.exit("Missing session or incomplete evidence. No retry.")
    except (ValueError,OSError) as exc:
        sys.exit("Evidence rejected. No retry. "+(str(exc) if type(exc) is ValueError else type(exc).__name__))
