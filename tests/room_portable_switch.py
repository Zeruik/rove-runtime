# SPDX-License-Identifier: MIT
"""Side-by-side consumer selection in a disposable, non-system project directory."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"tests"))
from room_cancel_candidate import fixture, prepare, child, record, save, run, PY, tree, require, digest
from room_receipt_checkpoint import FILES
from room_suite_check import SUITE, unpack

CLI = "bae312f4346d7547a101fb2f5b5cae965c1e8982fee1944944844f516cd4a9ac"


def select(app, pins):
    if {path.as_posix():digest(data) for path,data in tree(app).items()} != pins:
        raise ValueError("consumer file mismatch")
    return app


def history(app, data):
    output = subprocess.check_output([*PY, app/"rove_observation/rove_node.py", "--history"],
                                     input=(data/"room.rn1").read_bytes(), cwd=data, timeout=15)
    rows = [json.loads(line) for line in output.splitlines()]
    require(len(rows) == 12 and all(r["event"] == "history" for r in rows), "old data")
    return output


def review(work):
    source, original = fixture(work)
    home = work/"本地 读取"
    prior = home/"Room preview.2"
    unpack(ROOT/"build/room-kit-1.0.0-preview.2/rove-room-sdk-1.0.0-preview.2.zip", SUITE, prior)
    frozen = tree(prior)
    data = home/"历史 证据"
    shutil.copytree(source, data/"source")
    key = prepare(data, 3)
    pin = digest((data/"intent").read_bytes())
    save(home/"room.rn1", original["room.rn1"])
    save(data/"ack", child(record, (data, key, 103, "cancel"), 0))
    save(data/"room.rn1", original["room.rn1"])
    evidence = tree(data)
    baseline = history(prior, data)

    addon = home/"候选 v1"
    pkg = addon/"rove_observation"
    shutil.copytree(prior/pkg.name, pkg)
    for name in ("LICENSE", "NOTICE"):
        shutil.copyfile(prior/name, addon/name)
    pins = {"rove_observation/"+name:pin_value for name,pin_value in FILES.items()}
    pins.update({name:digest(frozen[Path(name)]) for name in ("LICENSE","NOTICE")})
    pins["room_receipt_view.py"] = CLI
    shutil.copyfile(ROOT/"examples/room_receipt_view.py", addon/"room_receipt_view.py")
    active = prior
    try:
        active = select(addon, pins)
    except ValueError as exc:
        require(str(exc) == "consumer file mismatch", "unexpected failure")
    require(active == prior and history(active, data) == baseline, "premature activation")
    shutil.copyfile(ROOT/"tools/rove_receipts_v1.py", pkg/"rove_receipts_v1.py")
    active = select(addon, pins)
    require(history(active, data) == baseline, "history changed")
    result = json.loads(run(*PY, active/"room_receipt_view.py", "--intent-sha256", pin,
                            "--cancel-id", "103", cwd=data))
    require(result == dict(operation=3, cancel_id=103, result="cancelled", cancellation="cancelled",
                           delivery="unknown", retry=False, reason="confirmed"), "cancel view")
    # Rollback by explicitly selecting the unchanged published path in a fresh interpreter.
    active = prior
    require(history(active, data) == baseline and tree(active) == frozen, "rollback")
    require(tree(data) == evidence and tree(source) == {Path(k):v for k,v in original.items()}, "data")
    print(json.dumps(dict(platform=sys.platform, python=sys.version.split()[0], prior=SUITE, cli=CLI,
                          incomplete="refused", rows=12, historyOutputSHA256=digest(baseline),
                          upgrade=result, rollback="identical", evidenceUnchanged=True),
                     separators=(",", ":")))


if __name__ == "__main__":
    require(__debug__ and Path.cwd() == ROOT, "checkout root without -O")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        review(Path(tmp))
