# SPDX-License-Identifier: MIT
"""One trusted C++ source, a local RN1 reader and a disposable history."""
import argparse
import asyncio
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.rove_graph import Graph, rn

TOPIC = "/lab/batch"


def usable(row, now, active, need):
    """A reader decision at a simulated instant, independent of processing."""
    if not active or row is None or row["event"] not in ("measurement", "late") or now < row["visible"]:
        return "unknown"
    if now - row["capture"] >= need.age:
        return "expired"
    return "current" if row["event"] == "measurement" else "unknown"


def reviewed_history(data, receipt, count):
    """Buffer this small trace until both the footer and the selected receipt agree."""
    if (not receipt or receipt.get("event") != "receipt" or receipt.get("state") != "complete"
            or receipt.get("counts") != {3: count}):
        raise ValueError("incomplete recording")
    lines = data.splitlines(keepends=True)
    rows = list(rn.history(lines))
    if lines[-1] != f"END {receipt.get('sha256')}\n".encode():
        raise ValueError("wrong recording")
    if len(rows) != count or any(r["event"] != "history" or r["kind"] != 3 for r in rows):
        raise ValueError("unexpected history")
    return rows


async def lesson(exe, archive, need):
    receipt = last = None
    async with Graph(exe) as graph:
        topic = graph.topics.get(TOPIC)
        if not topic or (topic.kind, topic.schema, topic.unit, topic.count) != (3, "batch/1", "batch", 3):
            raise ValueError("unsupported batch offer")
        print(f"offer={topic.name} schema={topic.schema} unit={topic.unit} count={topic.count}")
        print(f"need=age<{need.age // rn.MS}ms clock=sim_ns")
        async for event in graph.subscribe({TOPIC: ("batch/1", need)}, archive):
            if event["event"] in ("measurement", "late"):
                last = event
                at = event["visible"]
                status = usable(last, at, graph.state == "active", need)
                print(f"source={event['source']} seq={event['seq']} batch={event['value']} "
                      f"capture_ms={event['capture'] // rn.MS} visible_ms={at // rn.MS} "
                      f"event={event['event']} use={status}")
                if event["seq"] == 1:
                    # One explicit check during the gap before the next observation.
                    state = usable(last, 8 * rn.MS, graph.state == "active", need)
                    print(f"at_ms=8 seq=1 use={state}")
            elif event["event"] == "state" and event["state"] == "closed":
                state = usable(last, event["at"], graph.state == "active", need)
                print(f"closed_ms={event['at'] // rn.MS} use={state}")
            elif event["event"] == "receipt":
                receipt = event
        if not graph.complete:
            raise ValueError("incomplete recording")

    data = archive.read_bytes()
    rows = reviewed_history(data, receipt, topic.count)
    print(f"recording={receipt['state']} history_only={[r['value'] for r in rows]} "
          "processing=unknown retry=false")
    print(f"archive_sha256={sha256(data).hexdigest()}")


def main():
    parser = argparse.ArgumentParser(description="Synthetic batch review / 离线批次判读")
    parser.add_argument("--age-ms", type=int, choices=(8, 9), default=8,
                        help="exclusive age limit in simulated ms / 仿真年龄上限，到达即过期")
    need = rn.Intent(age=parser.parse_args().age_ms * rn.MS)
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="batch-", dir=build) as folder:
        exe = Path(folder) / ("batch.exe" if os.name == "nt" else "batch")
        subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
                        "-Iinclude", "examples/first_batch.cpp", "-o", exe],
                       cwd=ROOT, check=True, timeout=120)
        asyncio.run(lesson(exe, Path(folder) / "batch.rn1", need))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, asyncio.TimeoutError, subprocess.SubprocessError) as error:
        reason = str(error) if isinstance(error, ValueError) else type(error).__name__
        print(f"stopped={reason} processing=unknown retry=false", file=sys.stderr)
        sys.exit(2)
