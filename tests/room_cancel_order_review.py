# SPDX-License-Identifier: MIT
"""Offline fixed order and regression check."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from room_read_cut_review import ROOT, load, require

name = "room-cancel-order.jsonl"
for line in (ROOT/name).read_bytes().splitlines():
    r = json.loads(line)
    require(r["revision"] == "4d4e016bb09118bd43e3ba9e6415c4277305303b"
            and r["run"] == 52488930790 and r["job"] == 162381891149, "source")
prior = load("room-operations.jsonl")
current = load(name)
for distro in ("humble", "jazzy"):
    row = current.pop((distro, "RoomCancel"))
    require(row["archive"] == prior[distro, "RoomBinding"]["archive"], "archive")
    require((row["reader"],row["epoch"]) == ("B",2), "identity")
    require([r["operation"] for r in row["orders"]] == [2,3,4], "operations")
    for result in row["orders"]:
        op = result["operation"]
        state = "cancelled" if op == 2 else "history"
        reply = "cancelled" if op == 2 else "terminal"
        require(result["versions"] == [[1,"pending"],[2,"requested"],[3,state]], "trace")
        require(result["intent"] == "requested" and result["decision"] == reply, "decision")
        require(result["auditRows"] == (0 if op == 2 else 12), "internal")
        observed = dict(read=state,cancel=reply) if op != 4 else dict(read="unknown",cancel="unknown")
        require(result["observed"] == observed and result["retry"] is False, "observer")
require(len(prior) == 25 and prior == current, "regression")
print("Three receipt cases per distribution, 25 prior behaviors retained")
