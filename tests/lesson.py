# SPDX-License-Identifier: MIT
"""Black-box lesson check. Always pass a new empty working directory for output."""
import csv
import os
import hashlib
import json
from pathlib import Path
import subprocess
import sys

runtime, lesson, imu = (Path(s).resolve(strict=True) for s in sys.argv[1:])
record = Path("lesson-data/temperature.rvr")


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(*args, error=None):
    p = subprocess.run(args, capture_output=True, timeout=20)
    if error:
        check(p.returncode != 0 and error in p.stderr and not p.stdout, error)
    else:
        check(p.returncode == 0, p.stderr)
    return p.stdout


run(lesson, "replay", error=b"record_unavailable")
summary = run(lesson, "record")
original = record.read_bytes()
check(hashlib.sha256(original).hexdigest() ==
      "5eec10e9e0a44c155dafd8523025a9a6a8d7ac167755bc901681a09db1789fb6", "RVR1 fixture")
run(lesson, "record", error=b"lesson_exists")
check(record.read_bytes() == original, "record changed")
check(run(lesson, "replay") == summary.replace(b"record", b"replay"), "replay")
rows = [json.loads(x) for x in run(runtime, "replay", "--input", record, "--json").splitlines()]
check(len(rows) == 31 and rows[-1]["delivered"] == 30, "count")
for i, row in enumerate(rows[:-1], 1):
    check(row == dict(event="sample", sequence=i, stamp_ns=i*10**9+250000000,
                      celsius=18+(i*7 % 60)/8, variance=0), "temperature")
bad = Path("damaged")
bad.mkdir()
(bad/"lesson-data").mkdir()
copy = bad/record
copy.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
p = subprocess.run([lesson, "replay"], capture_output=True, cwd=bad, timeout=20)
check(p.returncode == 1 and b"wire_crc" in p.stderr and not p.stdout, "damaged copy")
if os.name == "posix":
    for name in ("fifo", "symlink", "directory-link"):
        root = Path(name)
        root.mkdir()
        if name == "directory-link":
            (root/"lesson-data").symlink_to(record.parent.resolve(), target_is_directory=True)
        else:
            (root/"lesson-data").mkdir()
            if name == "fifo":
                os.mkfifo(root/record)
            else:
                (root/record).symlink_to(record.resolve())
        p = subprocess.run([lesson, "replay"], capture_output=True, cwd=root, timeout=5)
        check(p.returncode == 1 and b"record_unavailable" in p.stderr and not p.stdout, name)
check(record.read_bytes() == original, "source changed")
data = run(imu).decode("ascii").splitlines()
samples = list(csv.DictReader(data))
check(len(samples) == 9, "IMU count")
for i, row in enumerate(samples, 1):
    check([row[k] for k in ("schema","source","stream","device","clock","origin_ns",
                            "drift_ppm","frame","seq")] ==
          ["kinet.recording/1","synthetic","imu","lesson.imu","local","0","0","world_xy","A"]
          and all(row[k] == "" for k in ("flags","x","y","vx","vy","cx","cy","battery","gray8")),
          "IMU metadata")
    check(None not in row and row["gray8"] == "" and int(row["n"]) == i-1 and
          float(row["ax"]) == i/8 and float(row["ay"]) == -i/16 and
          int(row["source_ns"]) == (i-1)*12500000 and
          int(row["received_ns"]) == int(row["source_ns"])+1000000, "IMU fields")
print(summary.decode().strip(), "RVR1", hashlib.sha256(original).hexdigest(), "IMU", len(samples))

# The lesson recording is also the integration fixture for the portable SDK.
# Source-only test. The packaged runtime has no SDK build dependency.
if os.environ.get("GITHUB_ACTIONS")=="true":
    here=Path(__file__).resolve().parent
    subprocess.run([sys.executable,"-I","-B",here/"sdk_preview.py",record.resolve()],
                   check=True,timeout=240)
    subprocess.run([sys.executable,"-I","-B",here/"h5_preview.py"],
                   check=True,timeout=270)
