# SPDX-License-Identifier: MIT
"""Local full-pair diagnostics. Prepare, calibrate, then measure exactly once."""
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build/demand-tail-phase-4ac28c0"
HELPER = ROOT / "tests/demand_tail_controls.cpp"
TRIAL = ROOT / "tests/demand_trial.cpp"
PLAN = ROOT / "docs/DEMAND-TAIL-PLAN.md"
ORIGINAL = ROOT / "evidence/demand-init-setup.json"
PRIOR = ROOT / "evidence/demand-init-debian.jsonl"
PIN = {
    PLAN: "d2ea60a29161298f42cdd9fcad85d4cbac42115d1990042869f9ff268f149d2f",
    ORIGINAL: "de8ca8a73478834970e470d34f4cec7d8ee8372b370b0d36066c24f0f98e4b88",
    PRIOR: "c2d353725b5a0bfb4955cd1d039316cfe2408225cffd1fadf057578da9aa4e4c",
    ROOT/"tests/demand_init.py": "08890482de301f88d8f2621c6eab200f747cc0903fbe0b17bba96151dbf7600c",
}
MODES = ("lazy", "prefix")
REAL = "_ZNSt6chrono3_V212steady_clock3nowEv"
EMPTY = "rove_empty_clock"
ARMS = dict(A="clear", B="first", C="clear-48", D="first-16", E="clear-empty", F="first-empty")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def encode(x):
    return (json.dumps(x, separators=(",", ":")) + "\n").encode()


def save(p, data):
    with p.open("xb") as f:
        f.write(data)


def invoke(label, cmd, *, timeout=30):
    """Only fixed tools and locally built tests. Keep private diagnostics on failure."""
    target = OUT / (label + ".out")
    err = OUT / (label + ".err")
    with target.open("xb") as out, err.open("xb") as errors:
        try:
            p = subprocess.run(cmd, cwd=ROOT, timeout=timeout, stdin=subprocess.DEVNULL,
                               stdout=out, stderr=errors,
                               env={"PATH": os.environ["PATH"], "LC_ALL": "C", "TMPDIR": str(OUT)})
        except subprocess.TimeoutExpired:
            save(OUT / (label + ".exit"), b"timeout\n")
            raise
    save(OUT / (label + ".exit"), f"{p.returncode}\n".encode())
    need(p.returncode == 0 and err.stat().st_size == 0, "inspect " + label)
    return target.read_bytes()


def build(label, *args):
    invoke("cc-" + label, ["g++", *prior.FLAGS, *args, "-o", OUT / label], timeout=120)


def object_info(name):
    """Check .text bytes and all its relocations BEFORE linking."""
    path = OUT / (name + ".o")
    text = invoke(name+"-text", ["objdump", "-s", "-j", ".text", path])
    rel = invoke(name+"-rel", ["objdump", "-r", "-j", ".text", path])
    code = text.split(b"Contents of section .text:\n")[1]
    reloc = rel.split(b"RELOCATION RECORDS FOR [.text]:\n")[1]
    original = reloc.count(REAL.encode())
    empty = reloc.count(EMPTY.encode())
    need((original, empty) == ((0, 14) if name.endswith("-empty") else (14, 0)),
         "unexpected clock relocations: " + name)
    return dict(object_sha256=digest(path), text_dump_sha256=sha256(code).hexdigest(),
                normalized_reloc_sha256=sha256(reloc.replace(EMPTY.encode(), REAL.encode())).hexdigest(),
                real=original, constant=empty)


def image_info(name):
    path = OUT / name
    rows = invoke(name+"-dis", ["objdump", "-d", "--no-show-raw-insn", path]).decode().splitlines()
    current = None
    sites = {k: [] for k in MODES}
    outer = []
    for line in rows:
        match = re.match(r"^[0-9a-f]+ <(.*)>:$", line)
        if match:
            symbol = match[1]
            current = None
            if "5traceI" in symbol and not symbol.endswith(".cold"):
                current = "lazy" if "4Lazy" in symbol else "prefix"
            elif symbol == "main":
                current = "main"
        if not current or not re.search(r"\bcall\s+", line):
            continue
        clock = REAL + "@plt" in line
        stub = "<" + EMPTY + ">" in line
        if not (clock or stub):
            continue
        offset = int(line.split(":")[0], 16)
        if current == "main":
            need(clock, "outer clock changed")
            outer.append(offset)
        else:
            need(stub == name.endswith("-empty"), "inner clock mismatch")
            sites[current].append(offset)
    need(len(outer) == 4 and all(len(v) == 7 for v in sites.values()), "clock sites: " + name)
    return dict(binary_sha256=digest(path), outer=outer, **sites)


def reader_paths(mode):
    if mode == "lazy":
        return ARMS
    return {**ARMS, "C": "clear-32", "D": "first-32"}


def source_hashes():
    paths = [*PIN, TRIAL, HELPER, Path(__file__), ROOT/"tests/demand_tail_review.py"]
    return {str(p.relative_to(ROOT)): digest(p) for p in paths}


def prepare():
    OUT.mkdir(parents=True, exist_ok=False)
    old = json.loads(ORIGINAL.read_bytes())
    compiler = invoke("version", ["g++", "--version"]).decode().splitlines()[0]
    need(compiler == old["compiler"] and platform.machine() == "x86_64", "requires the pinned native build")
    meta = dict(base="4ac28c078b1237266d31302de829c7e3525d5016", sources=source_hashes(),
                cpu=min(os.sched_getaffinity(0)), compiler=compiler, flags=prior.FLAGS,
                arch=platform.machine(), system=platform.freedesktop_os_release()["PRETTY_NAME"],
                ld=invoke("ld", ["ld", "--version"]).decode().splitlines()[0],
                objects={}, images={})
    build("clock", HELPER)
    meta["probe_sha256"] = digest(OUT/"clock")
    build("null.o", "-c", "-DROVE_TAIL_NULL", HELPER)
    for shift in (16, 32, 48):
        build(f"pad{shift}.o", "-c", f"-DROVE_TAIL_PAD={shift}", HELPER)
    src = TRIAL.read_text()
    at = src.index("namespace {")
    src = src[:at] + 'extern "C" std::chrono::steady_clock::time_point rove_empty_clock() noexcept;\n' + src[at:]
    src = src.replace("auto start=Clock::now();", "auto start=rove_empty_clock();", 1)
    src = src.replace("const Tick ns=elapsed(start);",
                      "const Tick ns=std::chrono::duration_cast<std::chrono::nanoseconds>"
                      "(rove_empty_clock()-start).count();")
    need(src.count("rove_empty_clock()") == 3, "two probe sites only")
    off = OUT / "demand_trial.cpp"
    save(off, src.encode())
    meta["constant_source_sha256"] = digest(off)
    for history, shifts in (("clear", (32, 48)), ("first", (16, 32))):
        folder = OUT / ("inc-" + history)
        (folder / "rove").mkdir(parents=True)
        header = folder / "rove/derived_result.hpp"
        data = (ROOT / prior.HEADER).read_bytes()
        if history == "first":
            data = data.replace(b"archive{};", b"archive;")
        save(header, data)
        need(digest(header) == old["layouts"][history]["header_sha256"], "header mismatch")
        for name, trial in ((history, TRIAL), (history+"-empty", off)):
            build(name+".o", "-c", "-I"+str(folder), "-Iinclude", "-Isrc/experimental", trial)
            meta["objects"][name] = object_info(name)
        base, null = (meta["objects"][x] for x in (history, history+"-empty"))
        for field in ("text_dump_sha256", "normalized_reloc_sha256"):
            need(base[field] == null[field], "probe changed compiled work: " + history + " " + field)
        obj = OUT/(history+".o")
        # The old .text alignment rounded the pad away. Change only the link
        # alignment in an intermediate copy, never the original object or executable.
        shifted = OUT/(history+"-placed.o")
        invoke(history+"-align", ["objcopy", "--set-section-alignment", ".text=16", obj, shifted])
        placement = object_info(history+"-placed")
        meta["objects"][history+"-placed"] = placement
        for field in ("text_dump_sha256", "normalized_reloc_sha256"):
            need(placement[field] == base[field], "different compiled section: " + field)
        build(history, obj)
        build(history+"-empty", OUT/(history+"-empty.o"), OUT/"null.o")
        for n in shifts:
            build(f"{history}-{n}", OUT/f"pad{n}.o", shifted)
        for ending in ("", "-empty", *(f"-{n}" for n in shifts)):
            name = history + ending
            meta["images"][name] = image_info(name)
        image = meta["images"][history]
        need(image["binary_sha256"] == old["layouts"][history]["binary_sha256"],
             "original build differs: " + history)
        for suffix, delta in [("-empty", 0), *((f"-{n}", n) for n in shifts)]:
            changed = meta["images"][history+suffix]
            need(changed["outer"] == image["outer"], "outer sites")
            for m in MODES:
                need(changed[m] == [v+delta for v in image[m]], "wrong displacement: "+history+suffix)
    for mode in MODES:
        loc = {a: meta["images"][n][mode] for a, n in reader_paths(mode).items()}
        need(loc["A"] == loc["D"] and loc["C"] == [v+64 for v in loc["B"]], "matched sites")
    save(OUT/"setup.json", encode(meta))
    print("Prepared and verified both old images, object code, relocations and clock positions.")


def schedule(calibration):
    for i, order in enumerate(("AABB", "BBAA") if calibration else
                              ("EABDCF", "FBCADE", "FCDBAE", "EDACBF"), 1):
        for mode in (MODES if i % 2 else MODES[::-1]):
            for arm in order:
                yield i, mode, arm


def run(calibration):
    meta = json.loads((OUT/"setup.json").read_bytes())
    cpu = meta["cpu"]
    need(meta["sources"] == source_hashes() and cpu == min(os.sched_getaffinity(0)), "setup changed")
    for name, info in meta["images"].items():
        need(digest(OUT/name) == info["binary_sha256"], "binary mismatch")
    prefix = ["taskset", "-c", str(cpu)]
    if calibration:
        need(digest(OUT/"clock") == meta["probe_sha256"], "probe changed")
        data = invoke("clock", [*prefix, OUT/"clock"])
        review.check_probe(review.lines(data))
    else:
        review.inspect(OUT, calibration_only=True)
    label = "self" if calibration else "cells"
    with (OUT/(label+".jsonl")).open("xb") as f:
        for i, (block, mode, arm) in enumerate(schedule(calibration), 1):
            name = reader_paths(mode)[arm]
            raw = invoke(f"{label}-{i:02d}", [*prefix, OUT/name, mode, "full-pair"])
            result = json.loads(raw)
            need(encode(result) == raw, "unexpected output framing")
            f.write(encode(dict(block=block, arm=arm, image=name, exit=0, stderr_bytes=0,
                                request_clock="constant" if arm in "EF" else "steady", result=result)))
            f.flush()
            prior.demand_trial.check(result, mode, "full-pair")
            need(result["store_bytes"] == 1032 and result["checks"] == 65536*(58 if mode=="lazy" else 33),
                 "changed work")
    print(json.dumps(review.inspect(OUT, calibration_only=calibration), separators=(",", ":")))


if __name__ == "__main__":
    if sys.platform != "linux" or sys.argv[1:] not in (["prepare"], ["calibrate"], ["measure"]):
        sys.exit("Linux only: demand_tail.py prepare | calibrate | measure")
    for path, expected in PIN.items():
        need(digest(path) == expected, "fixed source changed: " + path.name)
    sys.path.insert(0, str(ROOT/"tests"))
    import demand_init as prior
    import demand_tail_review as review
    prior.frozen()
    if sys.argv[1] == "prepare":
        prepare()
    else:
        run(sys.argv[1] == "calibrate")
