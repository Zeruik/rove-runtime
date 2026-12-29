# SPDX-License-Identifier: MIT
"""Use the other host's alpha.5 archive without regenerating it."""
import hashlib
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/"tools"))
from rove_pull import Reader
from rove_reader import local, MAX_RECORD

if not __debug__ or len(sys.argv)!=3:
    raise SystemExit("pull_peer.py trusted-example peer-room.rvr")
raw = local(Path(sys.argv[2]),MAX_RECORD)
digest = hashlib.sha256(raw).hexdigest()
assert digest == json.loads((root/"evidence/handoff.json").read_text())["files"]["room.rvr"]
r = Reader(raw)
seen = []
for gen, stop in ((1,7),(2,20)):
    r.connect(sys.argv[1],gen)
    try:
        while r.confirmed < stop:
            item = r.next()
            seen.append(item.sample.sequence)
            if gen == 1 and item.sample.sequence == stop:
                # Observe actual worker exit without an application confirmation.
                r._child.kill()
                r._child.wait(timeout=5)
                break
            r.confirm(item)
    finally:
        r.close(abort=gen==1)
    if gen==1:
        assert r.confirmed==6
        try:
            r.confirm(item)
        except ValueError:
            pass
        else:
            raise AssertionError("late confirmation")
assert seen == [*range(1,8),*range(7,21)] and r.confirmed==20
print(json.dumps(dict(host=sys.platform,archive=digest,seen=seen,confirmed=r.confirmed,
                      bytes=len(raw)+r.sent+r.received)))
