# SPDX-License-Identifier: MIT
"""Exercise trusted offline sources against both pinned Room kits."""
from hashlib import sha256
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


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "baseline":
        sys.exit("Use baseline ZIP_FOLDER")
    print(json.dumps(exercise(Path(sys.argv[2]).resolve(), baseline), indent=2))
