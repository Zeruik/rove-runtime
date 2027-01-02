# SPDX-License-Identifier: MIT
"""Reproduce the local batch lesson and exercise only pinned SDKs in new processes."""
import asyncio
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from zipfile import ZipFile
import zlib

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-I", "-B", "-S"]
SUFFIX = ".exe" if os.name == "nt" else ""
FLAGS = ["-std=c++17", "-O2", "-Wall", "-Wextra", "-Wpedantic", "-Werror", "-Iinclude"]
sys.path.insert(0, str(ROOT))
from tools.room_trial import PINS

# Fixed independent expectations. These are simulated nanoseconds.
HEADER = b"RGD1 /lab/source configured sim_ns 1\nTOPIC /lab/batch 3 batch/1 batch 3\n"
ROWS = b"RN1 lab 3 1 0 1000000 41\nRN1 lab 3 2 10000000 18000000 42\nRN1 lab 3 3 20000000 22000000 43\n"
BODY = HEADER + b"STATE 1 active 0\n" + ROWS + b"STATE 2 closed 23000000\n"
PIN = sha256(ROWS).hexdigest()
ARCHIVE = b"RN1-HISTORY\n" + ROWS + b"END " + PIN.encode() + b"\n"
EXPECTED = """offer=/lab/batch schema=batch/1 unit=batch count=3
need=age<8ms clock=sim_ns
source=lab seq=1 batch=41 capture_ms=0 visible_ms=1 event=measurement use=current
at_ms=8 seq=1 use=expired
source=lab seq=2 batch=42 capture_ms=10 visible_ms=18 event=late use=expired
source=lab seq=3 batch=43 capture_ms=20 visible_ms=22 event=measurement use=current
closed_ms=23 use=unknown
recording=complete history_only=[41, 42, 43] processing=unknown retry=false
""" + "archive_sha256=" + sha256(ARCHIVE).hexdigest() + "\n"
RELAXED = (EXPECTED.replace("age<8ms", "age<9ms")
           .replace("at_ms=8 seq=1 use=expired", "at_ms=8 seq=1 use=current")
           .replace("event=late use=expired", "event=measurement use=current"))


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def run(cmd, cwd, data=b"", timeout=15):
    p = subprocess.run(cmd, cwd=cwd, input=data, capture_output=True, timeout=timeout)
    if p.returncode != 0 or p.stderr:
        raise RuntimeError(f"{Path(cmd[0]).name} exit {p.returncode} stderr={p.stderr[:300]!r}")
    return p.stdout


def isolated_client(kit, mode):
    # Import the pinned published Python reader from the ZIP, never from the checkout.
    need(sha256(kit.read_bytes()).hexdigest() in PINS.values(), "unreviewed SDK")
    sys.path.insert(0, str(kit))
    from rove_observation import rove_node as sdk
    need(Path(sdk.__file__) == kit / "rove_observation/rove_node.py", "wrong client")
    data = sys.stdin.buffer.read(2049)
    need(len(data) <= 2048, "fixture too large")
    lines = data.splitlines(keepends=True)
    try:
        if mode == "history":
            return {"rows": list(sdk.history(lines))}
        need(mode in ("observe", "observe9"), "mode")
        age = 9_000_000 if mode == "observe9" else 8_000_000
        node = sdk.Node({3: sdk.Intent(age=age)})
        stream = io.BytesIO()
        writer = sdk.Recorder(stream)
        events = []
        for line in lines:
            events.extend(node.feed(line))
            writer.append(line)
        events.extend(node.close())
        writer.finish()
        return {"events": events, "archive": stream.getvalue().decode("ascii")}
    except ValueError as error:
        return {"rejected": str(error)}


async def mismatch(lesson, binary, target):
    async with lesson.Graph(binary) as graph:
        try:
            await anext(graph.subscribe({"/lab/batch": ("batch/2", lesson.rn.Intent(age=8_000_000))}, target))
        except ValueError as exc:
            need(str(exc) == "subscription_mismatch" and graph.tx == 0 and not target.exists(),
                 "mismatch side effects")
            return str(exc)
    raise ValueError("batch/2 accepted")


def check_review(lesson):
    receipt = dict(event="receipt", state="complete", counts={3: 3}, sha256=PIN)
    rows = lesson.reviewed_history(ARCHIVE, receipt, 3)
    need(all(lesson.usable(row, row["visible"], True, lesson.rn.Intent()) == "unknown" for row in rows),
         "history promoted")
    swapped = ROWS.replace(b" 43\n", b" 44\n")
    other = b"RN1-HISTORY\n" + swapped + b"END " + sha256(swapped).hexdigest().encode() + b"\n"
    rejected = {}
    for case, data, proof, expected in [
        ("missing_receipt", ARCHIVE, None, "incomplete recording"),
        ("truncated", b"RN1-HISTORY\n" + ROWS, receipt, "incomplete archive"),
        ("different_valid_file", other, receipt, "wrong recording"),
        ("count", ARCHIVE, dict(receipt, counts={3: 2}), "incomplete recording")]:
        try:
            lesson.reviewed_history(data, proof, 3)
        except ValueError as exc:
            need(str(exc) == expected, case)
            rejected[case] = str(exc)
        else:
            raise ValueError(case + " wrongly accepted")
    return rejected


def trial(assets, folder):
    from examples import first_batch as lesson
    sys.path.insert(0, str(ROOT / "tests"))
    from room_bash_trial import verify_zip

    command = [*PY, ROOT / "examples/first_batch.py"]
    output = run(command, ROOT, timeout=150).replace(b"\r\n", b"\n")
    relaxed = run([*command, "--age-ms", "9"], ROOT, timeout=150).replace(b"\r\n", b"\n")
    need(output == EXPECTED.encode() and relaxed == RELAXED.encode(), "reader decisions")
    report = dict(os=platform.system(), arch=platform.machine(), python=platform.python_version(),
                  gxx=run(["g++", "-dumpfullversion"], ROOT).decode().strip(),
                  stdout=output.decode().splitlines(), stdout_sha256=sha256(output).hexdigest(),
                  age9_stdout=relaxed.decode().splitlines(), age9_sha256=sha256(relaxed).hexdigest(),
                  inputs={k: sha256((ROOT / k).read_bytes()).hexdigest() for k in (
                      "examples/batch_route.hpp", "examples/first_batch.cpp", "examples/first_batch.py",
                      "tests/batch_clock.cpp", "tests/first_batch.py", "tools/rove_graph.py",
                      "tools/rove_node.py", "include/rove/local_graph.hpp")},
                  refused=check_review(lesson), kits=[], handoffs=[])
    paths = {v: assets / f"rove-room-sdk-{v}.zip" for v in PINS}
    saved = {}

    def client(version, mode, raw):
        return json.loads(run([*PY, Path(__file__).resolve(), "--client", paths[version], mode], folder, raw))

    def build(dest, src, name):
        binary = dest / (name + SUFFIX)
        run(["g++", *FLAGS, ROOT / src, "-o", binary], dest, timeout=120)
        return binary

    for version, zip_path in paths.items():
        count = verify_zip(zip_path, version)
        dest = folder / ("Room " + version)
        with ZipFile(zip_path) as kit:
            need(kit.read("VERSION").decode().strip() == version, "version")
            for key in ["include/rove/local_graph.hpp", "include/rove/runtime.hpp", "include/rove/wire.hpp",
                        "rove_observation/rove_node.py"]:
                need(kit.read(key) == (ROOT / key.replace("rove_observation/", "tools/")).read_bytes(), key)
            kit.extractall(dest)
        binary = build(dest, "examples/first_batch.cpp", "batch")
        need(run([binary], dest, b"LIST\n") == HEADER, "declaration")
        refused = asyncio.run(mismatch(lesson, binary, dest / "refused.rn1"))
        wire = run([binary], dest, b"RECORD RN1\n")
        need(wire == BODY + f"END {zlib.crc32(BODY)}\n".encode(), "wire/count/clock")
        # Pass the actual RN1 rows from that build to its released reader.
        received = b"".join(wire.splitlines(True)[3:6])
        message = client(version, "observe", received)
        other_age = client(version, "observe9", received)
        events = message["events"]
        need([(e["source"], e["seq"], e["value"], e["capture"], e["visible"], e["event"])
              for e in events] == [("lab", 1, 41, 0, 1000000, "measurement"),
                                    ("lab", 2, 42, 10000000, 18000000, "late"),
                                    ("lab", 3, 43, 20000000, 22000000, "measurement")], "reader")
        published = message["archive"].encode()
        need(other_age["events"] == [dict(e, event="measurement") for e in events], "9 ms demand")
        need(published == ARCHIVE == other_age["archive"].encode(), "preserved bytes")
        saved[version] = dest / "original.rn1"
        with saved[version].open("xb") as dst:
            dst.write(published)

        clock = build(dest, "tests/batch_clock.cpp", "clock")
        records = run([clock], dest).replace(b"\r\n", b"\n").splitlines(keepends=True)
        need(len(records) == 9 and records[4] == records[0] == records[2], "diagnostic rows")
        old = [client(version, "observe", b"".join(records[i:i+2])) for i in (0, 2)]
        need(old == [{"rejected": "gap, duplicate or old capture"},
                     {"rejected": "closed or clock regression, start a new session"}], "original behavior")
        need(records[5:8] == [b"capture_order\n", b"visibility_order\n", b"publish\n"], "guard")
        accepted = client(version, "observe", records[4] + records[8])["events"]
        need([(e["seq"], e["capture"], e["visible"], e["value"]) for e in accepted]
             == [(1, 100, 105, 41), (2, 101, 105, 43)], "sequence used on refusal")
        report["kits"].append(dict(sdk=version, zip_sha256=PINS[version], sbom_files=count,
                                   schema_refusal=refused, raw=wire.decode().splitlines(), events=events,
                                   age9_events=[e["event"] for e in other_age["events"]],
                                   same_archive_both_ages=True,
                                   diagnostic=[r.decode().strip() for r in records], original_refusals=old))

    for writer, other in [tuple(PINS), tuple(reversed(PINS))]:
        original = saved[writer].read_bytes()
        for reader in (writer, other, writer):
            result = client(reader, "history", original)
            need([(row["event"], row["source"], row["kind"], row["unit"], row["seq"],
                   row["capture"], row["visible"], row["value"]) for row in result["rows"]]
                 == [("history", "lab", 3, "batch", 1, 0, 1000000, 41),
                     ("history", "lab", 3, "batch", 2, 10000000, 18000000, 42),
                     ("history", "lab", 3, "batch", 3, 20000000, 22000000, 43)], "history changed")
        refusal = client(other, "history", b"RN1-HISTORY\n" + ROWS)
        need(refusal == {"rejected": "incomplete archive"}, "unsealed history")
        need(saved[writer].read_bytes() == original == ARCHIVE, "overwrote archive")
        report["handoffs"].append(dict(writer=writer, readers=[writer, other, writer],
                                       history_rows_each=3, bytes=len(original), truncated=refusal,
                                       sha256=sha256(original).hexdigest(), unchanged=True))
    need(all(sha256(p.read_bytes()).hexdigest() == PINS[v] for v, p in paths.items()), "changed kits")
    return report


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--client":
        print(json.dumps(isolated_client(Path(sys.argv[2]).resolve(), sys.argv[3])))
    elif len(sys.argv) == 2:
        work = ROOT / "build"
        work.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="batch-check-", dir=work) as tmp:
            assets = Path(sys.argv[1]).resolve()
            if sys.argv[1] == "--rebuild-pinned":
                from tools import room_kit, room_suite
                assets = Path(tmp) / "pinned"
                assets.mkdir()
                for kit in (room_kit, room_suite):
                    data = kit.build()
                    need(sha256(data).hexdigest() == PINS[kit.VERSION], "rebuilt SDK differs")
                    (assets / kit.NAME).write_bytes(data)
            result = trial(assets, Path(tmp))
        need(not Path(tmp).exists(), "temporary directory")
        print(json.dumps(result, indent=2))
    else:
        sys.exit("Supply --rebuild-pinned or a directory containing both original Room ZIPs")
