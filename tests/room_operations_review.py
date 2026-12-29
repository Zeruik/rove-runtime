# SPDX-License-Identifier: MIT
"""Compare the fixed single-activation read trial and previous local schedules."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from room_read_cut_review import ROOT, load, require

name = "room-operations.jsonl"
for line in (ROOT / name).read_bytes().splitlines():
    r = json.loads(line)
    require(r["revision"] == "d641e0d108c7ae88cf2dcdaeb7100e442a019e6b"
            and r["run"] == 52488104452 and r["job"] == 162379121068, "source")
prior = load("room-late-ack.jsonl")
current = load(name)
for distro in ("humble", "jazzy"):
    row = current.pop((distro, "RoomOperations"))
    require(row["archive"] == prior[distro, "RoomBinding"]["archive"], "archive")
    require(row["reader"] == "A" and row["epoch"] == 1 and row["ids"] == [2,3,4,5], "identity")
    require(row["rows"] == [12,12,0,12] and row["retry"] is False, "completion")
    require(row["before"] == ["unknown","unknown","cancelled","history"] and
            row["after"] == ["history","unknown","cancelled","history"], "late result")
    require(row["duplicateDenied"] == row["unmatched"] == 4, "negative cases")
require(len(prior) == 23 and prior == current, "prior regression")
print("Two operation traces verified, 23 prior behaviors retained")
