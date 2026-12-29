# SPDX-License-Identifier: MIT
"""Fixed local room session. Read-only tool, no path or command parameters."""
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
if (ROOT/"rove_observation").is_dir():
    from rove_observation import observation_mcp as m, room_delivery as rd
else:
    from tools import observation_mcp as m, room_delivery as rd


class ProgressProfile:
    names=frozenset(["rove_progress"])
    catalog=[dict(name="rove_progress",description="Read a local historical receipt prefix. Latest progress unknown.",
        annotations=dict(readOnlyHint=True,destructiveHint=False,openWorldHint=False),
        inputSchema=dict(type="object",additionalProperties=False,required=["reader"],
                         properties=dict(reader=dict(type="string",enum=list(rd.cuts.NAMES)))))]

    @staticmethod
    def lookup(data,name,args,token):
        m.require(set(args)=={"reader"} and args["reader"] in rd.cuts.NAMES)
        if token.is_set():
            return None
        try:
            session,closed=data
            return rd.read(session,args["reader"],closed=closed)
        except (OSError,RecursionError):
            raise ValueError("session unavailable") from None


if __name__=="__main__":
    if len(sys.argv)!=3 or sys.argv[1] not in ("live","closed"):
        sys.exit("Usage: room_progress.py live|closed SESSION")
    def send(message):
        sys.stdout.buffer.write(m.rn.encode(message))
        sys.stdout.buffer.flush()
    try:
        rd.locate(sys.argv[2])
        # One dedicated process, configure its protocol module before starting any worker.
        m.TOOLS,m.CATALOG,m.query=ProgressProfile.names,ProgressProfile.catalog,ProgressProfile.lookup
        m.Server((sys.argv[2],sys.argv[1]=="closed"),send).run(sys.stdin.buffer)
    except (ValueError,OSError):
        sys.exit("Room or stream unavailable")
