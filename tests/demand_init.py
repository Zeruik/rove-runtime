# SPDX-License-Identifier: MIT
"""Opt-in native Linux comparison against a frozen, unmodified demand_trial.cpp."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import demand_trial

OUT = ROOT / "build/demand-init-4ec77c2"
PLAN = "docs/DEMAND-INIT-PLAN.md"
HEADER = "src/experimental/rove/derived_result.hpp"
PINS = {
    PLAN: "1706bb00b2cf234c8689510c68c7514cc9ae03ebce4d8bb11b1db2b48ec4c288",
    HEADER: "99d4e328a369ed526454141863a2360fbf90ce6cf6c67bf371ce6aa71d4d8473",
    "tests/demand_trial.cpp": "97ca7bb7d43c59b0e2f66f31b38245d550603fa913abbe0f18863bb88249ae6c",
    "tests/demand_trial.py": "bd88e5fc88ac852c5c705a8ae8a80779c0043a42d6b794fe30a65a296267f3be",
    "src/experimental/rove/capability.hpp": "a7a45e549612ff83afcd98992057eb731f4671dd7718e20d78a8c0258987ff0b",
    "src/experimental/rove/mean_contract.hpp": "328901085a9af03441431638aa79fd1daf91606e4bddb677eab3aaaa0e8cdd3b",
    "include/rove/runtime.hpp": "bfb8aec790c0f7c284789f2e249dc8744edbdf6bfc363e6d52a3e7e760a70d97",
    "include/rove/wire.hpp": "971c3a8e98dadb4f8bd0a9ab85a4d81d1da37d4a6bd2877d2f2fb6a4ab24d3ad",
    "include/rove/local_graph.hpp": "f97ca78853e50fc062842263ed78c2698bdf931c88edb6b2f31291f38bf9ebe3",
    "tests/derived_result.cpp": "400714ce50a01e7203b46ebc241b04044d68b8debaecdc5422d48a5cd7d8c01f",
    "tests/mean_contract.cpp": "d185860e8ccd1be5bd9a9864ba3d8266272624c64497f70daa7d5c3ab7acc133",
    "examples/first_result.cpp": "85eb8ab2493d46bf2d8e06e031d30d63861b2056bef1d5f00cccbba34f1636db",
}
FIRST = "aabd7552e9439ec3766f54d73459770b53b89442e1a9b8e657629f2ac6cc5a37"
LESSON = "39c1aee8de14105865399281e46e80ad6e4f3486dc4973c1e90e3ab6b2f2c1ca"
FLAGS = "-std=c++17 -O2 -Wall -Wextra -Wpedantic -Werror".split()
MODES = {"A": ("clear", "lazy"), "B": ("first", "lazy"),
         "C": ("clear", "prefix"), "D": ("first", "prefix")}
CHECKS = {"idle": (0, 0), "sparse": (8, 5), "sparse-pair": (10, 6),
          "full": (50, 29), "full-pair": (58, 33)}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def line(obj):
    return (json.dumps(obj, separators=(",", ":")) + "\n").encode()


def frozen():
    for name, expected in PINS.items():
        need(digest(ROOT / name) == expected, "fixed source changed: " + name)


def schedule():
    profiles = list(CHECKS)
    for n, order in enumerate(("ABDC", "BCAD", "CDBA", "DACB") * 2, 1):
        for profile in (profiles if n <= 4 else profiles[::-1]):
            for key in order:
                yield n, key, profile


def invoke(key, cmd, timeout=30):
    # Retain stdout and stderr even if validation, timeout or compilation fails.
    out, err = OUT / (key + ".out"), OUT / (key + ".err")
    with out.open("xb") as so, err.open("xb") as se:
        try:
            p = subprocess.run(cmd, cwd=ROOT, stdout=so, stderr=se, stdin=subprocess.DEVNULL,
                               env={"PATH": os.environ["PATH"], "LC_ALL": "C", "TMPDIR": str(OUT)},
                               timeout=timeout)
        except subprocess.TimeoutExpired:
            save(OUT / (key + ".exit"), b"timeout\n")
            raise
    save(OUT / (key + ".exit"), f"{p.returncode}\n".encode())
    need(p.returncode == 0 and err.stat().st_size == 0, "inspect " + key + " logs")
    return out.read_bytes()


def regression(name, data):
    if name == "first_result":
        need(sha256(data).hexdigest() == LESSON, "lesson mismatch")
        return data
    rows = [json.loads(s) for s in data.splitlines()]
    if name == "demand_slots":
        need(rows == [dict(sessions=64, checked_commits=256, forbidden_reads=1856,
                           input_bytes=32, record_bytes=160, store_bytes=1032)], "slot boundary")
    # The two old tests print auxiliary timings. Compare all outputs except those timings.
    return b"".join(line({k: v for k, v in r.items() if k != "ns"}) for r in rows)


def prepare():
    OUT.mkdir(parents=True, exist_ok=False)
    cpu = min(os.sched_getaffinity(0))
    setup = dict(base="4ec77c2140dcd6c567d2e45782f6907ee293abee", plan_sha256=PINS[PLAN],
                 trial_sha256=PINS["tests/demand_trial.cpp"], runner_sha256=digest(Path(__file__)),
                 guard_sha256=digest(ROOT / "tests/demand_slots.cpp"), cpu=cpu,
                 system=platform.freedesktop_os_release()["PRETTY_NAME"], arch=platform.machine(),
                 compiler=invoke("compiler", ["g++", "--version"]).decode().splitlines()[0],
                 flags=FLAGS, warmup=128, sessions=65536, latency_buffer_bytes=4194304,
                 schedule_sha256=sha256(line(list(schedule()))).hexdigest(), layouts={})
    reference = {}
    for layout in ("clear", "first"):
        folder = OUT / layout
        (folder / "rove").mkdir(parents=True)
        header = folder / "rove/derived_result.hpp"
        raw = (ROOT / HEADER).read_bytes()
        if layout == "first":
            old = b"std::array<Record,4> archive{};"
            need(raw.count(old) == 1, "non-unique change")
            raw = raw.replace(old, b"std::array<Record,4> archive;")
        save(header, raw)
        need(digest(header) == (FIRST if layout == "first" else PINS[HEADER]), "overlay")
        info = dict(header_sha256=digest(header), regressions={})
        setup["layouts"][layout] = info
        for src in ["tests/demand_slots.cpp", "tests/derived_result.cpp", "tests/mean_contract.cpp",
                    "examples/first_result.cpp", "tests/demand_trial.cpp"]:
            name = Path(src).stem
            key = layout + "/" + name
            dep = folder / (name + ".d")
            extra = (["-fsanitize=undefined", "-fno-sanitize-recover=all", "-D_GLIBCXX_ASSERTIONS"]
                     if name == "demand_slots" else [])
            invoke(key + "-cc", ["g++", *FLAGS, *extra, "-I" + str(folder), "-Iinclude",
                                 "-Isrc/experimental", "-MMD", "-MF", dep, src, "-o", folder / name], 120)
            need(str(header) in dep.read_text().replace("\\ ", " "), "missing isolated header")
            if name == "demand_trial":
                info["binary_sha256"] = digest(folder / name)
                continue
            data = invoke(key, [folder / name])
            fixed = regression(name, data)
            need(reference.setdefault(name, fixed) == fixed, "regression mismatch: " + key)
            info["regressions"][name] = dict(lines=len(data.splitlines()),
                                             checked_sha256=sha256(fixed).hexdigest())
    frozen()
    save(OUT / "setup.json", line(setup))
    print("Prepared both isolated layouts. Read setup.json before measuring.")


def measure():
    setup = json.loads((OUT / "setup.json").read_bytes())
    need(setup["runner_sha256"] == digest(Path(__file__)) and setup["plan_sha256"] == PINS[PLAN]
         and setup["guard_sha256"] == digest(ROOT / "tests/demand_slots.cpp")
         and setup["schedule_sha256"] == sha256(line(list(schedule()))).hexdigest(), "setup changed")
    cpu = setup["cpu"]
    need(cpu == min(os.sched_getaffinity(0)), "CPU selection changed")
    need(list(setup["layouts"]) == ["clear", "first"], "missing layout")
    for layout, info in setup["layouts"].items():
        need(digest(OUT / layout / "demand_trial") == info["binary_sha256"], "binary changed")
    with (OUT / "timing.jsonl").open("xb") as evidence:
        for i, (n, key, profile) in enumerate(schedule(), 1):
            layout, mode = MODES[key]
            binary = OUT / layout / "demand_trial"
            raw = invoke(f"cell-{i:03d}", ["taskset", "-c", str(cpu), binary, mode, profile])
            row = json.loads(raw)
            need(raw == line(row), "unexpected output framing")
            evidence.write(line(dict(round=n, arm=key, exit=0, stderr_bytes=0, result=row)))
            evidence.flush()
            demand_trial.check(row, mode, profile)
            need(row["checks"] == 65536 * CHECKS[profile][mode == "prefix"]
                 and row["store_bytes"] == 1032, f"cell {i} work or capacity changed")
    frozen()
    print("Captured all 160 processes. Review timing.jsonl separately.")


if __name__ == "__main__":
    if sys.platform != "linux" or sys.argv[1:] not in (["prepare"], ["measure"]):
        sys.exit("Linux only: demand_init.py prepare | measure")
    frozen()
    (prepare if sys.argv[1] == "prepare" else measure)()
