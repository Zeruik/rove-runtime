# SPDX-License-Identifier: MIT
"""Exercise trusted offline sources against both pinned Room kits."""
from hashlib import sha256
import io
import json
from pathlib import Path
import platform
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from first_batch import FLAGS, PINS, PY, SUFFIX, need, run
from room_bash_trial import verify_zip
import rn1_order_cases as ref


def client(kit, mode, data, folder):
    command = [*PY, ROOT / "tests/first_batch.py", "--client", kit, mode]
    return json.loads(run(command, folder, data))


def compile_in(folder, source, name):
    binary = folder / (name + SUFFIX)
    run(["g++", *FLAGS, "-I" + str(ROOT / "src/experimental"), ROOT / source, "-o", binary],
        folder, timeout=120)
    return binary


def baseline(kit, folder):
    binary = compile_in(folder, "tests/rn1_order_before.cpp", "original")
    rows = run([binary], folder).replace(b"\r\n", b"\n")
    need(rows == ref.BEFORE, "original rows")
    prefix = b"".join(rows.splitlines(True)[:2])
    first = client(kit, "observe", prefix, folder)
    need([e["value"] for e in first["events"]] == [41] and
         first["archive"].encode() == ref.seal(prefix), "batch-only reader")
    live = client(kit, "observe", rows, folder)
    history = client(kit, "history", ref.seal(rows), folder)
    need(live == history == {"rejected": ref.CLOCK_ERROR}, "global visibility counterexample")
    return dict(original=rows.decode().splitlines(), prefix_visible=[105, 108],
                subscribed_values=[41], observe=live, sealed_history=history)


def exercise(assets, probe):
    ref.historical()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    report = dict(os=platform.system(), arch=platform.machine(), python=platform.python_version(),
                  gxx=run(["g++", "-dumpfullversion"], ROOT).decode().strip(), flags=FLAGS,
                  cases_sha256=sha256(Path(ref.__file__).read_bytes()).hexdigest(), kits=[])
    with tempfile.TemporaryDirectory(prefix="rn1-order-", dir=build) as tmp:
        for version, pin in PINS.items():
            kit = assets / f"rove-room-sdk-{version}.zip"
            count = verify_zip(kit, version)
            folder = Path(tmp) / ("Room " + version)
            with ZipFile(kit) as original:
                for path in ("include/rove/local_graph.hpp", "include/rove/runtime.hpp",
                             "include/rove/wire.hpp", "rove_observation/rove_node.py"):
                    local = ROOT / path.replace("rove_observation/", "tools/")
                    need(original.read(path) == local.read_bytes(), "different source " + path)
                original.extractall(folder)
            result = probe(kit, folder)
            need(sha256(kit.read_bytes()).hexdigest() == pin, "kit changed")
            report["kits"].append(dict(version=version, sha256=pin, sbom_files=count, **result))
    need(not Path(tmp).exists(), "temporary files retained")
    return report


def normal_client(kit):
    # The earlier lesson client caps its input at 2 KiB. This independent
    # consumer accepts only the fixed 3,640-byte ordinary workload.
    need(sha256(kit.read_bytes()).hexdigest() in PINS.values(), "unverified kit")
    data = sys.stdin.buffer.read(3641)
    need(len(data) == 3640 and sha256(data).hexdigest() == ref.NORMAL, "normal load")
    sys.path.insert(0, str(kit))
    from rove_observation import rove_node as sdk
    need(Path(sdk.__file__) == kit / "rove_observation/rove_node.py", "wrong SDK")
    reader = sdk.Node({k: sdk.Intent(age=8000000) for k in (1, 2, 3)})
    output = io.BytesIO()
    recorder = sdk.Recorder(output)
    events = []
    for line in data.splitlines(True):
        events.extend(reader.feed(line))
        recorder.append(line)
    events.extend(reader.close())
    recorder.finish()
    sealed = output.getvalue()
    need(sealed == ref.seal(data), "normal history bytes")
    return dict(events=events, rows=list(sdk.history(sealed.splitlines(True))),
                archive_bytes=len(sealed), archive_sha256=sha256(sealed).hexdigest())


def expected(rows, history=False, only_batch=True):
    result = []
    for k, c, v, value, seq in rows:
        if isinstance(seq, str) or (only_batch and k != 3 and not history):
            continue
        row = dict(schema="RN1", source="lab", kind=k, seq=seq, capture=c, visible=v, value=value,
                   unit={1: "mC", 2: "m%RH", 3: "batch"}[k])
        if history:
            row.update(event="history")
        else:
            row.update(at=v, event="measurement" if v < c + 8000000 else "late")
        result.append(row)
    return result


def source(binary, folder, rows):
    data = "".join(" ".join("?" if x is None else str(x) for x in row[:4]) + "\n"
                   for row in rows).encode("ascii")
    lines = run([binary], folder, data).replace(b"\r\n", b"\n").splitlines()
    need(len(lines) == len(rows) + 2 and lines[0] == b"rn1-order/1" and
         lines[-1] == b"closed\t", "contract, count or close")
    body = bytearray()
    decisions = []
    for line, row in zip(lines[1:-1], rows, strict=True):
        status, wire = line.split(b"\t")
        wanted = "emitted" if isinstance(row[4], int) else row[4]
        need(status.decode("ascii") == wanted, f"status {row} {status}")
        if wanted == "emitted":
            need(wire + b"\n" == ref.raw([row]), f"emitted row {row}")
            body.extend(wire + b"\n")
        else:
            need(not wire, f"refusal emitted data {row}")
        decisions.append(line.decode("ascii").rstrip("\t"))
    need(body == ref.raw(rows), "altered or dropped rows")
    return bytes(body), decisions


def candidate(kit, folder):
    binary = compile_in(folder, "tests/rn1_order_driver.cpp", "candidate")
    # Additional finding, outside the frozen time vectors. Exercise the point
    # after Route::sample allocated a sequence but did not render canonical RN1.
    grouped = run([binary, "--grouped"], folder).replace(b"\r\n", b"\n").splitlines()
    need(grouped == [b"RN1 lab 3 1 100 8,000,100 41", b"encoding_error\t", b"closed\t"],
         "format fault or unsafe continuation")
    refused = client(kit, "observe", grouped[0] + b"\n", folder)
    need(set(refused) == {"rejected"}, "accepted digit grouping")
    previous = ref.historical()
    old = client(kit, "history", previous, folder)
    need(old == {"rows": expected(ref.CASES["old"], history=True)}, "old archive")
    cases = {}
    for name, rows in ref.CASES.items():
        data, decisions = source(binary, folder, rows)
        observed = client(kit, "observe", data, folder)
        archive = observed["archive"].encode()
        need(observed["events"] == expected(rows), name + " visibility")
        need(archive == ref.seal(data), name + " history bytes")
        if name == "old":
            need(archive == previous, "old digest")
        reviewed = client(kit, "history", archive, folder)
        need(reviewed == {"rows": expected(rows, history=True)}, name + " history")
        cases[name] = dict(offers=decisions, after_close="closed",
                           batch_events=[e["event"] for e in observed["events"]],
                           history_rows=len(reviewed["rows"]), history_bytes=len(archive),
                           history_sha256=sha256(archive).hexdigest())

    rows = ref.normal()
    data, _ = source(binary, folder, rows)
    command = [*PY, Path(__file__).resolve(), "--normal", kit]
    load = json.loads(run(command, folder, data))
    need(load["events"] == expected(rows, only_batch=False) and
         load["rows"] == expected(rows, history=True), "ordinary reader or archive")
    events = [e["event"] for e in load["events"]]
    need(len(events) == 96 and events.count("measurement") == 90 and events.count("late") == 6,
         "ordinary eligibility")
    normal = dict(bytes=len(data), raw_sha256=sha256(data).hexdigest(),
                  measurement=events.count("measurement"), late=events.count("late"),
                  history_rows=len(load["rows"]), history_bytes=load["archive_bytes"],
                  history_sha256=load["archive_sha256"])
    return dict(old_read_sha256=sha256(previous).hexdigest(), old_history_rows=len(old["rows"]),
                cases=cases, normal=normal,
                grouped=dict(legacy=grouped[0].decode(), reader=refused,
                             guarded=[s.decode() for s in grouped[1:]]))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Use baseline or candidate followed by ZIP_FOLDER")
    target = Path(sys.argv[2]).resolve()
    if sys.argv[1] == "--normal":
        print(json.dumps(normal_client(target)))
    elif sys.argv[1] in ("baseline", "candidate"):
        mode = sys.argv[1]
        result = exercise(target, baseline if mode == "baseline" else candidate)
        if mode == "candidate":
            result["source"] = {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in (
                "src/experimental/rove/rn1_order.hpp", "tests/rn1_order_driver.cpp", "tests/rn1_order.py")}
        print(json.dumps(result, indent=2))
    else:
        sys.exit("Unknown mode")
