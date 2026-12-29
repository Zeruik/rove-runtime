# SPDX-License-Identifier: MIT
"""Exercise the published SDK on a trusted local synthetic graph adapter."""
import asyncio
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from examples.room_receipts import lesson, BODY, report


async def validate(base):
    blob = (ROOT/"build/obs-release/final.zip").read_bytes()
    pin = hashlib.sha256(blob).hexdigest()
    assert pin == "55f9820509c91dfe27dd14aa1ed3873bd2cb000157d22a8527f82d683d4cfebc"
    with zipfile.ZipFile(BytesIO(blob)) as z:
        z.extractall(base)
    sys.path.insert(0,str(base))
    import rove_observation as sdk
    from rove_observation import rove_graph, rove_fanout
    assert Path(sdk.__file__).parent == base/"rove_observation"
    args = rove_graph, rove_fanout
    plain, empty, unseen, before = await lesson(*args, enabled=False)
    raw, logs, results, values = await lesson(*args)
    assert plain == raw and before == values and not any(empty.values())
    assert all(f["delivery"] == "unknown" for r in unseen.values() for f in r["facts"].values())
    path = base/"room.rn1"
    path.write_bytes(raw)
    archive = sdk.history(path, expected_sha256=BODY)
    assert len(archive) == 9 and values == dict(ordinary=[21000,21100,21200,21400,21500],
                                               lagging=[], humidity=[45000,45100])
    assert results["ordinary"]["file"] == "820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"
    t = results["ordinary"]["facts"]
    assert [n for n,f in t.items() if f["processing"]=="confirmed"] == [1,3,5,6]
    assert t[2]["delivery"] == "delivered" and t[2]["processing"] == "unknown"
    assert t[4]["delivery"] == "expired" and t[4]["at"] == 38000000
    assert results["lagging"]["gaps"] == [dict(first=1,last=6,causes=dict(overflow=4,closed=2))]
    slow = results["lagging"]["facts"]
    assert all(f["delivery"] == "gap" and f["history"] == (n==2) for n,f in slow.items())
    assert results["humidity"]["terminal"] == "revoked"
    assert results["humidity"]["facts"][3]["delivery"] == "unknown"
    assert results["humidity"]["facts"][1]["processing"] == "confirmed"
    session = results["ordinary"]["binding"]["session"]
    rejects = {}

    def verify(log, key="ordinary", digest=BODY):
        return report(raw,digest,session,key,2 if key=="humidity" else 1,log)

    def reject(name,*params):
        try:
            verify(*params)
        except ValueError as exc:
            rejects[name] = str(exc)
        else:
            raise AssertionError(name)

    first = logs["ordinary"]
    assert verify(first[:1])["facts"][1]["processing"] == "unknown"
    assert verify(first[:1])["terminal"] == "unsealed"
    reject("body",first,"ordinary","0"*64)
    reject("reader",first,"lagging")
    reject("duplicate",first[:2]+first[1:])
    reject("missing",first[:2]+first[3:])
    reject("detached_ack",first[1:])
    reject("after_revoke",logs["humidity"]+logs["humidity"][-1:],"humidity")
    assert rejects["after_revoke"] == "already_closed"
    bad = deepcopy(first)
    bad[2][1]["at"] = 0
    reject("sim_regression",bad)
    assert rejects["sim_regression"] == "sim_clock"
    reject("cross_history",first+logs["lagging"][-1:])
    reject("repeated_history",logs["lagging"]+logs["lagging"][-1:],"lagging")
    for key, value in (("generation",2),("session","0"*32),("seq",True),("at",0),("schema","RFM2")):
        altered = deepcopy(first)
        altered[0][1][key] = value
        reject(key,altered)
    bad = deepcopy(first)
    bad[0][1]["row"]["value"] += 1
    reject("value",bad)
    bad = deepcopy(first)
    bad[1][0] = bad[0][0]-1
    reject("host_time",bad)
    bad = deepcopy(logs["lagging"])
    bad[0][1]["causes"]["overflow"] += 1
    reject("gap_count",bad,"lagging")
    bad = deepcopy(first)
    last = bad[-1][0]
    bad.append([last,dict(logs["lagging"][-1][1],reader="ordinary")])
    reject("unknown_retry",bad)
    assert raw == path.read_bytes()
    wire = json.dumps(logs,separators=(",",":")).encode()
    for key, log in json.loads(wire).items():
        assert verify(log,key) == results[key]
    return dict(platform=sys.platform, sdk=pin, archive_bytes=len(raw), events_bytes=len(wire),
                baseline=before, results=results, rejected=rejects, events=logs)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        print(json.dumps(asyncio.run(validate(Path(tmp))),separators=(",",":")))
