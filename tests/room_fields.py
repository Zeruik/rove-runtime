# SPDX-License-Identifier: MIT
"""Offline field contract only. Optional directory of six pinned upstream .msg files."""
import asyncio
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import room_fields as api
from tools.observation_entry import history

PINS = {
    "noeticHeader": "5e64e71bb8d9d47019367f6a621934aab7e6ffedc6cfdcc912486aa5576ed693",
    "jazzyHeader": "d2cea14630e39ed0fa5b432ba9160a7c38855b9427d3344f99e83e83facb53c2",
    "noeticTemperature": "7b83ca79195008dcfc5d3f19342167d7ec10309c0b09d0ea61b482f2d0bbb961",
    "jazzyTemperature": "20a8580f84dbc063d87c3e1b902494149428272749844fa1dbf24fa80575be82",
    "noeticRelativeHumidity": "dc573ec1eeb4e47d1d8a3a824fefdeabd57340d4ea3cd5d03c54b9541817a11c",
    "jazzyRelativeHumidity": "bd9cff7bdebac733030ec1de6a66f004bf4f31924078a3170984d338352e649a",
}


def official(folder):
    for name, pin in PINS.items():
        raw = (folder/(name+".msg")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == pin
        fields = [line.partition("#")[0].split() for line in raw.decode().splitlines()]
        legacy = name.startswith("noetic")
        if name.endswith("Header"):
            expected = ["uint32 seq", "time stamp"] if legacy else ["builtin_interfaces/Time stamp"]
            expected.append("string frame_id")
        else:
            field = "temperature" if name.endswith("Temperature") else "relative_humidity"
            expected = ["Header header" if legacy else "std_msgs/Header header",
                        "float64 "+field, "float64 variance"]
        assert [x for x in fields if x] == [x.split() for x in expected]


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("accepted invalid mapping")


def check(exe, path):
    events = asyncio.run(api.room(exe, path))
    archive = history(path)
    assert len(archive) == 9
    for ros in (1, 2):
        pairs = [api.project(e, ros) for e in events]
        checked = api.verify_stream(pairs, events, ros)
        assert [x["value"] for x in checked] == [45000, 45100, 45200]
        assert [x["relative_humidity"] for x, _ in pairs] == [0.45, 0.451, 0.452]
        assert all(r["variance"] is None and r["event"] == "mapped" for r in checked)
        for i, (msg, side) in enumerate(pairs):
            expected = {"frame_id": "room_air"}
            if ros == 1:
                expected.update(seq=i+1, stamp={"secs": 0, "nsecs": i*20000000})
            else:
                expected.update(stamp={"sec": 0, "nanosec": i*20000000})
            assert msg["header"] == expected and side["visible"] == i*20000000+1000000
        for bad in (45.0, float("nan"), -0.1, 0.450001, True, 0.47):
            altered = deepcopy(pairs)
            altered[0][0]["relative_humidity"] = bad
            reject(lambda: api.verify_stream(altered, events, ros))
        for field, value in (("variance", .01), ("variance", True), ("extra", 2)):
            altered = deepcopy(pairs)
            altered[0][0][field] = value
            reject(lambda: api.verify_stream(altered, events, ros))
        for key, value in (("clock", "utc"), ("type", "unknown"), ("session", "not-a-session"),
                           ("seq", 2), ("taken", 8000000), ("visible", -1)):
            altered = deepcopy(pairs)
            altered[0][1][key] = value
            reject(lambda: api.verify_stream(altered, events, ros))
        for override in (dict(topic="/other"), dict(generation=2), dict(event="hint"),
                         dict(row=dict(events[0]["row"], unit="%"))):
            reject(lambda: api.project(dict(events[0], **override), ros))
        reject(lambda: api.project(archive[1], ros))
        reject(lambda: api.verify_stream(pairs[:-1], events, ros))
        reject(lambda: api.verify_stream(pairs[::-1], events, ros))
        reject(lambda: api.verify_stream(pairs, events, 3-ros))
        altered = deepcopy(pairs)
        altered[1][1].update(capture=0, visible=1000000, taken=1000000)
        altered[1][0]["header"]["stamp"] = pairs[0][0]["header"]["stamp"]
        reject(lambda: api.verify_stream(altered, events, ros))
        for value in (0, 1, 100000):
            e = deepcopy(events[0])
            e["row"]["value"] = value
            assert api.verify_stream([api.project(e, ros)], [e], ros)[0]["value"] == value
    return dict(platform=sys.platform, archive_rows=len(archive), profile="RRH1", ros_live=False,
                noetic_fields=3, jazzy_fields=3, ratios=[m["relative_humidity"] for m, _ in pairs],
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("assertions required")
    if len(sys.argv) == 3:
        official(Path(sys.argv[2]))
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as folder:
        print(json.dumps(dict(check(sys.argv[1], Path(folder)/"lab.rn1"),
                              pinned_definitions=6 if len(sys.argv) == 3 else 0)))
