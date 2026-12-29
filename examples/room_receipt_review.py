# SPDX-License-Identifier: MIT
"""Offline developer review from two pinned Room kits and saved native summaries."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/"tests")]
from observation_package import EXT, unpack
from room_hosted import PY, run
from room_kit import PIN as FIRST
from room_suite_check import SUITE
from room_managed import PIN, load
from room_binding import identities
from room_event_origin import export
from room_events import project
from room_read_cut import Gate, OperationBook, Trial, require
from room_read_cut_review import load as summaries


def challenge(session, rows):
    failures = [json.loads(line) for line in
                (ROOT/"evidence/room-model-before.jsonl").read_bytes().splitlines()]
    events = [["history2"], ["cancelled2"], ["history3"],
              ["cancel2", "history2"], ["read2", "cancelled2"]]
    require([f["events"] for f in failures] == events, "counterexample set")
    outcomes = []
    for item in failures:
        gate = Gate()
        gate.activate(session, rows)
        ticket = gate.grant("A", session)
        book = OperationBook(ticket, gate)
        steps = item["events"]
        if len(steps) == 2:
            cancel = steps[0] == "cancel2"
            status, data = gate.read("A", ticket, lambda: gate.cancel(ticket, 2) if cancel else None, 2)
            require((status, data) == (("cancelled", ()) if cancel else ("history", tuple(rows))), "read")
        last = steps[-1]
        verdict = book.accept((ticket, int(last[-1])), last[:-1])
        state = [gate.epoch, [gate.used.get((ticket, i), "idle") for i in (2, 3)],
                 [book.open[ticket, i] for i in (2, 3)]]
        require(state == item["expected"] and state != item["actual"], str(steps))
        require(verdict == ("conflict" if len(steps) == 2 else "unconfirmed"), verdict)
        outcomes.append(verdict)
    return outcomes


def check_native(trial, cuts):
    saved = summaries("room-model.jsonl")
    for platform in ("linux", "humble", "jazzy"):
        saved.pop((platform, "RoomModel"))
    require(len(saved) == 27 and saved == summaries("room-cancel-order.jsonl"), "prior summaries")
    for distro in ("humble", "jazzy"):
        binding = saved[distro, "RoomBinding"]
        require(binding["archive"] == PIN and binding["current"] is False, "archive")
        selected = [t for t in binding["trace"] if t[2] == "selected"]
        require(len(selected) == 14 and sum(t[3] == "active" for t in selected) == 3, "states")
        for row in selected:
            require(row[4:] == (["history", 12] if row[3] == "active" else ["unavailable", 0]), "access")
        require(saved[distro, "RoomReadCut"]["rounds"] == cuts, "deactivation")
        require(saved[distro, "RoomLateAck"]["orders"] == trial.report, "late")
        require(saved[distro, "RoomCancel"]["orders"] == json.loads(json.dumps(trial.cancel_orders)), "cancel")
        require(saved[distro, "RoomOperations"] == dict(kind="RoomOperations", distro=distro,
                                                        archive=PIN, **trial.operations), "IDs")


def snapshot(folder):
    return {p.name: p.read_bytes() for p in folder.iterdir()}


def review(work):
    kits = [work/"one", work/"two"]
    for n, digest in enumerate((FIRST, SUITE), 1):
        version = "1.0.0-preview." + str(n)
        package = ROOT/"build"/("room-kit-"+version)/("rove-room-sdk-"+version+".zip")
        unpack(package, digest, kits[n-1])
    run("g++", "-std=c++17", "-O2", "-Iinclude", "examples/room_profile.cpp",
        "-o", "profile"+EXT, cwd=kits[0])

    def cli(n, *args):
        script = ("examples/room_cli.py", "examples/room_flow.py")[n]
        return json.loads(run(*PY, script, *args, cwd=kits[n]))

    seals, histories, originals = [], [], {}
    for _ in range(2):
        result = cli(0, "run", "--history", "--change", "20", "9")
        sid, pin = result["session"], result["history"]["pin"]
        src, dest = [k/"build/profile-history"/sid for k in kits]
        originals[src] = originals[dest] = snapshot(src)
        shutil.copytree(src, dest)
        first, second = [cli(i, "inspect", sid, "--pin", pin) for i in range(2)]
        require(first == second and first["samples"] == 12 and not first["current"], "kit readback")
        histories.append(second)
        seals.append(originals[src]["sealed"])
        rows = load(originals[src]["room.rn1"])
    origin = export(histories, project)
    sessions = identities(seals, origin, sha256(origin).digest(), PIN)
    verdicts = challenge(sessions[0], rows)
    trial = Trial()
    cuts = []
    for session in sessions:
        trial.gate.activate(session, rows)
        trial.begin(session, rows)
        trial.gate.deactivate()
        cuts.append(trial.finish())
    check_native(trial, cuts)
    require(all(snapshot(folder) == data for folder, data in originals.items()), "changed history")
    run(*PY, "examples/room_compat_review.py")
    print(json.dumps(dict(platform=sys.platform, sdk=[FIRST, SUITE], archive=PIN, sessions=len(sessions),
                          rowsEach=len(rows), unchangedCopies=len(originals), rejected=verdicts,
                          observer=trial.operations["after"], cancellation=trial.cancel_orders,
                          savedSummaries=27, nativeRerun=False, retry=False), separators=(",", ":")))


if __name__ == "__main__":
    require(__debug__ and Path.cwd() == ROOT, "run from repository root without -O")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as folder:
        review(Path(folder))
