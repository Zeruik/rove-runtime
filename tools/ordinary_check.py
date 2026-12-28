# SPDX-License-Identifier: MIT
"""Compare the ordinary header against af41bc0. Run with -I -B, optional --save."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

BASE = "af41bc09ad2fc46199f44ccb0aa63f262129ceaf"
HEADER = "include/rove/runtime.hpp"
TEST = "tests/ordinary.cpp"
ROOT = Path(__file__).resolve().parents[1]
WIN = sys.platform == "win32"
EXE = "ordinary.exe" if WIN else "ordinary"
FLAGS = ["-std=c++17", "-O2", "-g0", "-ffp-contract=off", "-frandom-seed=ordinary", "-Iinclude"]
LINK = ["-s"] + (["-static", "-Wl,--no-insert-timestamp", "-lpsapi"] if WIN else [])


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def call(cwd, *args):
    env = dict(os.environ, TEMP=str(cwd), TMP=str(cwd), TMPDIR=str(cwd), GIT_OPTIONAL_LOCKS="0")
    return subprocess.check_output(args, cwd=cwd, env=env, timeout=120)


def compare(save):
    build = ROOT / "build"
    evidence = ROOT / "evidence"
    for item in (build, evidence, ROOT / TEST, ROOT / HEADER):
        require(item.resolve(strict=True) == item, "unexpected redirection")
    require(WIN or sys.platform == "linux", "unsupported platform")
    system = "windows" if WIN else ("wsl" if "microsoft" in platform.release().lower() else "linux")
    destination = evidence / ("ordinary-" + ("win" if WIN else system) + ".json")
    if save:
        require(not destination.exists() and not destination.is_symlink(), "evidence already exists")
    compiler = shutil.which("g++")
    require(compiler and Path(compiler).is_absolute(), "g++ unavailable")
    # Keep compiler temporaries and both independent builds below this project's build directory.
    work = Path(tempfile.mkdtemp(prefix="ordinary-", dir=build))
    baseline = call(work, "git", "-c", "safe.directory=" + ROOT.as_posix(), "-C", ROOT,
                    "show", BASE + ":" + HEADER)
    current = (ROOT / HEADER).read_bytes()
    test = (ROOT / TEST).read_bytes()
    version = call(work, compiler, "-dumpfullversion").decode("ascii").strip()
    images = {}
    for label, data in (("baseline", baseline), ("current", current)):
        folder = work / label
        (folder / "include/rove").mkdir(parents=True)
        (folder / "tests").mkdir()
        (folder / HEADER).write_bytes(data)
        (folder / TEST).write_bytes(test)
        call(folder, compiler, *FLAGS, "-c", TEST, "-o", "ordinary.o")
        call(folder, compiler, "ordinary.o", *LINK, "-o", EXE)
        images[label] = (folder / EXE).read_bytes()

    trials = []
    for pair in (1, 2, 3):
        order = ("current", "baseline") if pair == 2 else ("baseline", "current")
        for name in order:
            folder = work / name
            metrics = json.loads(call(folder, folder / EXE))
            require(metrics["verified_deliveries"] == 2 * metrics["publications"] and
                    not any(metrics[k] for k in ("dropped", "sequence_gaps", "rejected")) and
                    0 <= metrics["p50_ns"] <= metrics["p95_ns"] <= metrics["p99_ns"],
                    "counter or timing invariant")
            trials.append(dict(pair=pair, variant=name, **metrics))
    require(current == (ROOT / HEADER).read_bytes() and test == (ROOT / TEST).read_bytes(),
            "source changed during comparison")
    result = dict(os=system, architecture=platform.machine(), compiler="g++ " + version,
                  baseline_commit=BASE, test_sha256=sha(test), compile_flags=FLAGS, link_flags=LINK,
                  header_sha256=dict(baseline=sha(baseline), current=sha(current)),
                  executable_sha256={name: sha(blob) for name, blob in images.items()},
                  identical_executables=images["baseline"] == images["current"],
                  workload="One Runtime writer, two depth-one reject readers. One sample in flight.",
                  latency="Nearest rank, before publish through second take, excluding checks.",
                  throughput="Includes sample creation, timing and full validation. Excludes warmup.",
                  caveat="Short local runs. Timer granularity and scheduling noise limit interpretation.",
                  trials=trials)
    encoded = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if save:
        with destination.open("x", encoding="ascii", newline="\n") as out:
            out.write(encoded)
    print(encoded, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true", help="write new platform evidence, never replace")
    compare(parser.parse_args().save)
