# SPDX-License-Identifier: MIT
"""One late cancellation. Query twice, then substitute the wrong kind of receipt."""
from pathlib import Path
import json
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tests"))
from room_cancel_candidate import fixture, prepare, child, record, save, run, PY, tree, require, digest
from room_receipt_checkpoint import FILES


def review(work):
    source, original = fixture(work)
    app = work/"consumer"
    pkg = app/"rove_observation"
    pkg.mkdir(parents=True)
    for name, pin in FILES.items():
        src = ROOT/"tools" if name == "rove_receipts_v1.py" else work/"kit"/pkg.name
        data = (src/name).read_bytes()
        require(digest(data) == pin, "candidate drift")
        save(pkg/name, data)
    shutil.copyfile(ROOT/"examples/room_receipt_view.py", app/"view.py")
    case = work/"writer"
    shutil.copytree(source, case/"source")
    key = prepare(case, 4)
    pin = digest((case/"intent").read_bytes())
    save(work/"room.rn1", original["room.rn1"])
    reply = child(record, (case, key, 104, "late"), 0)
    selection = work/"selected"
    selection.mkdir()
    for name in ("intent", "request", "decision", "body", "commit"):
        shutil.copyfile(case/name, selection/name)
    save(selection/"ack", reply)
    save(selection/"room.rn1", original["room.rn1"])
    cmd = [*PY, app/"view.py", "--intent-sha256", pin, "--cancel-id", "104"]
    before = tree(selection)
    first = json.loads(run(*cmd, cwd=selection))
    require(first == dict(operation=4, cancel_id=104, result="committed", cancellation="too-late",
                          delivery="unknown", reason="confirmed", retry=False), "consumer")
    require(first == json.loads(run(*cmd, cwd=selection)) and before == tree(selection), "query changed evidence")
    wrong = work/"wrong"
    shutil.copytree(selection, wrong)
    save(wrong/"receipt", reply)
    bad = json.loads(run(*cmd, cwd=wrong))
    require(bad == dict(first, delivery_error="invalid-receipt"), "ack misattributed")
    require(original == {p.name:p.read_bytes() for p in source.iterdir()}, "archive changed")
    print(json.dumps(dict(platform=sys.platform, python=sys.version.split()[0], view=first,
                          rereadUnchanged=True, substituted=bad["delivery_error"]), separators=(",", ":")))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        review(Path(tmp))
