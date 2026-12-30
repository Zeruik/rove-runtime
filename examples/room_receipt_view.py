# SPDX-License-Identifier: MIT
"""Offline read-only consumer for one selected synthetic Room cancellation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rove_observation import rove_receipts_v1 as sdk


def snapshot():
    data = {}
    for name in ("intent", "room.rn1", "request", "decision", "ack", "body", "commit", "receipt"):
        path = Path(name)
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        if not stat.S_ISREG(info.st_mode) or path.resolve() != Path.cwd()/name:
            raise ValueError("regular files only")
        with path.open("rb") as stream:
            value = stream.read(8193)
        if not 0 < len(value) <= 8192:
            raise ValueError("invalid size")
        data[name] = value
    return data


def report(pin, cancel_id):
    out = dict(result="unknown", cancellation="unknown", delivery="unknown", retry=False)
    try:
        files = snapshot()
        if files != snapshot():
            return dict(out, reason="reselect")
        intent = files["intent"]
        if sha256(intent).hexdigest() != pin:
            return dict(out, reason="selection-mismatch")
        version, archive, (sid, stamp, reader, epoch, op) = json.loads(intent)
        if version != "request/1" or type(stamp) is not list or len(stamp) != 3:
            raise ValueError("expected supervisor request")
        key = sid, tuple(stamp), reader, epoch, op
        commit = files.get("commit", b"")
        view = sdk.verify_cancel(key, cancel_id, archive, files["room.rn1"], files["request"],
                                 files.get("decision", b""), files.get("ack", b""),
                                 body=files.get("body", b""), commit=commit)
        if view.reason == "invalid":
            raise ValueError("invalid evidence")
        out.update(operation=op, cancel_id=cancel_id, result=view.audit,
                   cancellation=view.caller, reason=view.reason)
        if "receipt" in files:
            expected = json.dumps(["receipt/1", key, sha256(commit).hexdigest(), "history"],
                                  separators=(",", ":")).encode("ascii")
            if view.audit == "committed" and files["receipt"] == expected:
                out["delivery"] = "acknowledged"
            else:
                out["delivery_error"] = "invalid-receipt"
        return out
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        return dict(out, reason="invalid")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--intent-sha256", required=True)
    parser.add_argument("--cancel-id", required=True, type=int)
    args = parser.parse_args()
    result = report(args.intent_sha256, args.cancel_id)
    print(json.dumps(result, separators=(",", ":")))
    if result["reason"] in ("invalid", "selection-mismatch", "reselect"):
        sys.exit(2)
