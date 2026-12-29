# SPDX-License-Identifier: MIT
"""Offline fixed late receipt comparison against the prior two-reader run."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from room_read_cut_review import ROOT, load, require

name = "room-late-ack.jsonl"
for line in (ROOT / name).read_bytes().splitlines():
    r = json.loads(line)
    require(r["revision"] == "c62928b0d2f6dcda6bf1a4d33311d820af1da260"
            and r["run"] == 52487260888 and r["job"] == 162376292270, "source")
prior = load("room-read-cut.jsonl")
current = load(name)
for distro in ("humble", "jazzy"):
    row = current.pop((distro, "RoomLateAck"))
    cut = prior[distro, "RoomReadCut"]
    require(row["archive"] == cut["archive"] and row["current"] is False
            and row["retry"] is False, "identity")
    first, second = cut["rounds"]
    require(row["final"] == second["receipts"] == {"A": "revoked", "B": "unknown"}, "final")
    require(len(row["orders"]) == 2, "count")
    for index, order in enumerate(row["orders"]):
        require(order["phase"] == ("active", "after_stop")[index], "phase")
        require(order["late"] == [[n, first["receipts"][n]] for n in ("A", "B")], "prior")
        require(order["current"] == ({"A":"unknown", "B":"unknown"}, row["final"])[index],
                "cross-session mutation")
        require(order["closeUnknown"] == 2 and order["retry"] is False and
                [order[k] for k in ("unmatched", "duplicate", "conflict")] == [6, 2, 2], "negatives")
require(len(prior) == 21 and prior == current, "regression")
print("Two late receipt orders per distribution, 21 prior behaviors retained")
