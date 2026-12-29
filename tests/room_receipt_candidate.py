# SPDX-License-Identifier: MIT
"""Import the internal module from an isolated copy alongside the old SDK reader."""
from pathlib import Path
import json
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"examples"))
from room_supervisor_review import fixture, prepare, PIN, child, writer, run, PY, snapshot, require
from room_read_cut import Gate, OperationBook
from room_managed import load

CHECK = r"""
import json, sys
from pathlib import Path
from hashlib import sha256
sys.path.insert(0, str(Path.cwd()))
from rove_observation import rove_receipts_v1 as sdk
from rove_observation.rove_node import history

assert Path(sdk.__file__).resolve().parent == Path.cwd()/"rove_observation"
raw, body, commit, ack = [Path(n).read_bytes() for n in ("room.rn1","body","commit","ack")]
request, pin, (sid, stamp, reader, epoch, op) = json.loads(Path("intent").read_bytes())
assert request == "request/1" and sha256(raw).hexdigest() == pin
def key(i):
    return sid, tuple(stamp), reader, epoch, i

k = key(op)
ok = sdk.verify(k, pin, raw, body, commit, ack)
assert ok == ("committed","history","confirmed")
assert sdk.verify(k, pin, raw, body, commit) == ("committed","unknown","missing")
assert sdk.verify(k, pin, raw, body, commit, ack[:-1]).caller == "unknown"
assert sdk.verify(k, pin, raw, body, commit[:-1], ack).audit == "unknown"
assert sdk.verify(k, pin, raw[:-1], body, commit, ack).audit == "unknown"
assert sdk.verify(key(3), pin, raw, body, commit, ack).audit == "unknown"
assert sdk.verify(key(True), pin, raw, body, commit, ack).reason == "invalid"
assert sdk.verify((sid, (stamp[0], "0"*32, stamp[2]), reader, epoch, op), pin,
                  raw, body, commit, ack).audit == "unknown"
reasons = []
for i, versions, reply, oracle in json.loads(Path("cases").read_bytes()):
    result = sdk.observe(key(i), key(i), versions, key(i), reply)
    assert result.caller == "unknown" and result.reason == oracle
    reasons.append(result.reason)
assert reasons == ["unconfirmed"]*3 + ["conflict"]*2
cancel = [[1,"pending"],[2,"requested"],[3,"cancelled"]]
assert sdk.observe(k,k,cancel[:-1],k,"cancelled").audit == "unknown"
assert sdk.observe(k,k,cancel,key(3),"cancelled").caller == "unknown"
assert sdk.observe(k,k,cancel,k,"cancelled") == ("cancelled","cancelled","confirmed")
assert sdk.observe(k,k,cancel).caller == "unknown"
print(json.dumps(dict(platform=sys.platform,version=sdk.VERSION,rows=len(list(history(raw.splitlines(True)))),
                      archive=pin,review=ok,rejected=reasons,isolated=True),separators=(",",":")))
"""


def review(work):
    source, original = fixture(work)
    case = work/"request"
    shutil.copytree(source, case/"source")
    key = prepare(case, 2)
    standalone = work/"isolated"
    package = standalone/"rove_observation"
    shutil.copytree(work/"kit"/"rove_observation", package)
    shutil.copyfile(ROOT/"tools/rove_receipts_v1.py", package/"rove_receipts_v1.py")
    archive = source/"room.rn1"
    ack = child(writer, (standalone, archive, key, "confirmed"), 0)
    (standalone/"ack").write_bytes(ack)
    shutil.copyfile(case/"intent", standalone/"intent")
    shutil.copyfile(archive, standalone/"room.rn1")
    rows = load(original["room.rn1"])
    cases = []
    for line in (ROOT/"evidence/room-model-before.jsonl").read_bytes().splitlines():
        item = json.loads(line)
        events = item["events"]
        gate = Gate()
        gate.activate(key[:2], rows)
        ticket = gate.grant("A", key[:2])
        book = OperationBook(ticket, gate)
        if len(events) == 2:
            gate.read("A", ticket, lambda: gate.cancel(ticket, 2) if events[0]=="cancel2" else None, 2)
        op, reply = int(events[-1][-1]), events[-1][:-1]
        target = ticket, op
        verdict = book.accept(target, reply)
        require(book.open[target] == item["expected"][2][op-2] == "unknown", "old observer")
        cases.append([op, gate.versions.get(target, []), reply, verdict])
    (standalone/"cases").write_text(json.dumps(cases), encoding="ascii")
    before = snapshot(source)
    result = json.loads(run(*PY, "-c", CHECK, cwd=standalone))
    require(result["rows"] == 12 and result["archive"] == PIN, "reader")
    require(before == original == snapshot(source) and (standalone/"room.rn1").read_bytes()
            == original["room.rn1"], "mutation")
    print(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    require(__debug__ and Path.cwd()==ROOT, "checkout root without -O")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        review(Path(tmp))
