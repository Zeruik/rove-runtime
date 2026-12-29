#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Offline acceptance of two already reviewed and extracted release packages.

Run with Python 3.10+ -I -B. The package directories and scratch parent must
be inside this checkout's build directory. Verify archive digests separately
before extraction. A package's own manifest cannot establish its authenticity.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
import notice

WIN = os.name == "nt"
EXT = ".exe" if WIN else ""
TARGET = "windows-x86_64" if WIN else "linux-x86_64"
OLD, NEW = "0.1.0-alpha.5", "0.1.0-alpha.6"
PIN = ("c2519361f8abbebeb2fadbf8f695781d1ed9f13e44cd495a75a95d8b37239b0f" if WIN else
       "634ef8d83271f37c3f2908ac692439303492070e94c0877a39ff8867bb314c12")
APP, MANAGER, NOTIFY = ("bin/rove-" + name + EXT for name in ("runtime", "manage", "notify"))
stage = "preflight"


class Failure(Exception):
    pass


def check(ok, reason):
    if not ok:
        raise Failure(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def scoped(path):
    absolute = path.absolute()
    resolved = absolute.resolve(strict=True)
    check(absolute == resolved and resolved.is_relative_to(ROOT / "build")
          and resolved.is_dir(), "outside_build")
    return resolved


def verify_tree(folder, version):
    """Verify the exact manifest including paths, extras, SBOM and version."""
    entries = {}
    total = 0
    for current, dirs, files in os.walk(folder, onerror=walk_error):
        for name in dirs + files:
            path = Path(current) / name
            check(not path.is_symlink() and path.resolve(strict=True) == path, "redirect")
        for name in files:
            path = Path(current) / name
            rel = path.relative_to(folder).as_posix()
            check(path.is_file() and re.fullmatch(r"[A-Za-z0-9._/-]+", rel), "member")
            size = path.stat().st_size
            total += size
            check(0 < size <= 16*1024**2 and total <= 64*1024**2, "size")
            entries[rel] = digest(path.read_bytes())
    checksum = entries.pop("SHA256SUMS")
    expected = "".join(entries[k] + "  " + k + "\n" for k in sorted(entries))
    check((folder / "SHA256SUMS").read_bytes() == expected.encode("ascii"), "manifest")
    required = {APP, MANAGER, "bin/rove-preview"+EXT, "LICENSE", "NOTICE", "SBOM.cdx.json"}
    if WIN:
        required.add("RoveSetup.exe")
    check(required <= entries.keys() and NOTIFY in entries, "layout")
    for name in ("worker", "delivery"):
        check(("bin/rove-"+name+EXT in entries) == (version == NEW), "client_layout")
    check((folder / "VERSION").read_bytes() == (version + "\n").encode(), "version")
    component = json.loads((folder / "SBOM.cdx.json").read_bytes())["metadata"]["component"]
    check(component["version"] == version and component["name"] == "rove-runtime"
          and component["author"] == "TechABJ", "sbom")
    if version == OLD:
        check(checksum == PIN, "previous_manifest_pin")
    return checksum


def walk_error(exc):
    raise exc


def exercise(args):
    global stage
    check(WIN or sys.platform == "linux", "unsupported_platform")
    old, new, scratch = map(scoped, (args.old, args.new, args.work))
    check(not old.is_relative_to(new) and not new.is_relative_to(old)
          and not scratch.is_relative_to(old) and not scratch.is_relative_to(new), "overlap")
    compiler = shutil.which("g++")
    check(compiler and Path(compiler).is_absolute(), "compiler")
    hashes = {OLD: verify_tree(old, OLD), NEW: verify_tree(new, NEW)}
    timings = {}
    with tempfile.TemporaryDirectory(dir=scratch, prefix="candidate6-") as temp:
        work = Path(temp)
        env = dict(os.environ, TMP=temp, TEMP=temp, TMPDIR=temp)
        root = work / "Rove SDK"
        old_image, new_image = (root / "versions" / v for v in (OLD, NEW))
        first = work / "旧记录 room.rvr"
        second = work / "room.rvr"
        marker = root / "retained.rvr"

        def run(label, *cmd, data=b"", code=0, timeout=30):
            global stage
            stage = label
            start = time.perf_counter()
            result = subprocess.run(cmd, cwd=work, env=env, input=data,
                                    capture_output=True, timeout=timeout)
            timings[label] = round((time.perf_counter()-start)*1000, 3)
            check(result.returncode == code, "exit_" + str(result.returncode))
            if code:
                check(not result.stdout, "partial_output")
            return result.stdout

        def manage(action, current, previous="", source=None):
            # Keep an external manager throughout, never run uninstall from the image.
            manager = old if action == "install" else new
            extra = ["--source", source] if source else []
            raw = run(action + "_" + (current[-1:] or "none") + previous[-1:],
                      manager / MANAGER, action, "--root", root, *extra)
            state = json.loads(raw)
            check(state["ok"] is True and not state["pending"] and not state["error"]
                  and not state["removing"] and state["current"] == current
                  and state["previous"] == previous and state["contact"] == "TechABJ <zeruik@qq.com>",
                  "manager_state")
            if current:
                text = f"ROVE-STATE-1 {TARGET}\n{current}\n{previous}\n\nready\n"
                for version in sorted(v for v in (current, previous) if v):
                    text += version + " " + hashes[version] + "\n"
                journal = text.encode("ascii")
                check((root / ".rove/current").read_bytes() ==
                      journal + digest(journal).encode("ascii") + b"\n", "activation_journal")

        def active(current, previous=""):
            manage("status", current, previous)
            manage("verify", current, previous)
            image = root / "versions" / current
            check(verify_tree(image, current) == hashes[current], "installed_tree")
            check(run("cli_" + current[-1] + previous[-1:], image / APP, "version").strip()
                  == current.encode("ascii"), "cli_version")

        def rows(data, count, recorded=0):
            events = [json.loads(line) for line in data.splitlines()]
            check(len(events) == count+1 and events[-1]["delivered"] == count
                  and events[-1]["recorded"] == recorded and events[-1]["status"] == "completed",
                  "summary")
            return events[:-1]

        def replay(label, image, path, reference):
            data = run(label, image / APP, "replay", "--input", path, "--json")
            check(rows(data, len(reference)) == reference, "sample_mismatch")

        manage("install", OLD, source=old)
        active(OLD)
        baseline = rows(run("capture4", old_image / APP, "demo", "--scene", "greenhouse",
                            "--record", first, "--json"), 180, 180)
        original = first.read_bytes()
        check(len(original) == 8656 and original[:4] == b"RVR1", "old_recording")
        with marker.open("xb") as retained:
            retained.write(original)
        replay("old_native", old_image, first, baseline)
        manage("update", NEW, OLD, new)
        active(NEW, OLD)
        replay("old_on_new", new_image, first, baseline)

        notify = new_image / NOTIFY
        stream = run("save5", notify, "--save", "--velocity", "--events")
        fresh = notice.recording()
        check(second.read_bytes() == fresh and stream == notice.events(True, 936), "velocity")
        check(run("default5", notify, "--events") == notice.events(False, 936), "unexpected_hint")
        measured = notice.display(notice.REFRESH)
        check(run("display5", notify, "--display") == measured and
              run("velocity_display5", notify, "--velocity", "--display") == measured,
              "display_mismatch")
        run("display_conflict", notify, "--display", "--record", code=2)
        limited = ("--velocity", "--budget", "144")
        check(run("empty_display", notify, *limited, "--display") == b"", "implicit_fallback")
        check(run("fallback_display", notify, *limited, "--fallback", "--display")
              == notice.display(notice.ORDINARY), "ordinary_samples")
        check(run("fallback_events", notify, *limited, "--fallback", "--events")
              == notice.events(True, 144), "fallback_close")
        run("inspect5", notify, "--inspect", data=stream)
        run("truncated5", notify, "--inspect", data=stream[:-1], code=2)
        run("refuse_overwrite", notify, "--save", code=2)
        check(second.read_bytes() == fresh, "overwrite")
        reference = [dict(event="sample", sequence=i, stamp_ns=i*100000000,
                          celsius=20+i/8 if i <= 7 else 23, variance=0.04) for i in range(1, 21)]
        replay("new_native", new_image, second, reference)
        check(run("notify_version", notify, "--version").strip() == NEW.encode(), "notify_version")
        focus = run("focus8", notify, "--at", "8", "--velocity")
        check(focus.count(b"Measured #") == 1 and
              b"Measured #8 = 23 C | miss | hints disabled" in focus and
              b"notice budget exhausted" not in focus and
              b"correction of #7 with #8 | residual 2" in focus, "focus")
        run("invalid_focus", notify, "--at", "21", code=2)

        # Build only from the installed images. No project source include path.
        for src, label in ((old_image / "examples/room.cpp", "room"), (new_image / "examples/notify.cpp", "notify")):
            exe = work / (label + EXT)
            run("compile_" + label, compiler, "-std=c++17", "-O2", "-ffp-contract=off",
                "-I", new_image / "include", src, "-o", exe, timeout=180)
            if label == "room":
                check(run("sdk_room", exe).splitlines() ==
                      [b"3 750000000 ns 20.4 C", b"4 1000000000 ns 20.6 C", b"dropped=2"],
                      "old_source")
            else:
                check(run("sdk_events", exe, "--velocity", "--events") == stream, "sdk_events")
                check(run("sdk_record", exe, "--record") == fresh, "sdk_record")
                check(run("sdk_display", exe, "--velocity", "--display") == measured, "sdk_display")
                run("sdk_inspect", exe, "--inspect", data=stream)

        for name in ("delivery", "worker", "wake", "expiry"):
            exe = work / (name + EXT)
            run("build_" + name, compiler, "-std=c++17", "-pthread", "-I", new_image / "include",
                new_image / "examples" / (name+"_sdk.cpp"), "-o", exe, timeout=180)
            check(run("sdk_" + name, exe).strip(), "empty_sdk_output")
        worker = new_image / ("bin/rove-worker"+EXT)
        check(run("worker_version", worker, "--version").splitlines()[0] == NEW.encode(), "worker")
        for name, flags in (("ordinary", ["ordinary"]), ("poll", ["50", "--poll"]),
                            ("event", ["50", "--event"])):
            report = json.loads(run("display_" + name, worker, *flags, "--screen"))
            check(report["wake"] == name and report["temperature"]["samples"] == 57
                  and report["humidity"]["samples"] == 19, "display_archive")
            for topic in ("temperature", "humidity"):
                surface = report[topic]["surface"]
                check(surface["events"][-1][0] == "revoked" and surface["expiry_receipts"] > 0,
                      "display_shutdown")
        check(json.loads(run("delivery", new_image / ("bin/rove-delivery"+EXT)))["mode"] == "v1", "delivery")
        manage("rollback", OLD, NEW)
        active(OLD, NEW)
        replay("old_after_rollback", old_image, first, baseline)
        replay("new_after_rollback", old_image, second, reference)
        check(run("old_notify", old_image / NOTIFY, "--version").strip() == OLD.encode(), "rollback_notify")
        manage("uninstall", "")
        check(not (root / "versions").exists() and not (root / ".rove").exists(), "uninstall")
        check(first.read_bytes() == marker.read_bytes() == original and
              second.read_bytes() == fresh, "data_retention")
        stage = "source_integrity"
        check(verify_tree(old, OLD) == hashes[OLD] and verify_tree(new, NEW) == hashes[NEW],
              "changed_package")
    print(json.dumps(dict(platform=TARGET, manifests_sha256=hashes, old_rvr_sha256=digest(original),
                          new_rvr_sha256=digest(fresh), rdn_sha256=digest(stream),
                          recorded=[180, 20], event_bytes=len(stream), display_bytes=len(measured),
                          fallback_bytes=len(notice.display(notice.ORDINARY)), cross_replay=True,
                          old_example_new_headers=True, sdk_notify=True, sdk_expiry=True, installed_screens=True, exclusive_save=True,
                          rollback=True, uninstall=True, data_retained=True, elapsed_ms=timings),
                     separators=(",", ":")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old", type=Path, help="reviewed extracted alpha.5 directory")
    parser.add_argument("new", type=Path, help="reviewed extracted alpha.6 directory")
    parser.add_argument("--work", type=Path, default=ROOT / "build", help="existing scratch parent")
    try:
        exercise(parser.parse_args())
    except Exception as exc:
        # Keep absolute paths and child stderr out of public evidence.
        print(json.dumps({"ok": False, "stage": stage,
                          "reason": str(exc) if isinstance(exc, Failure) else type(exc).__name__}))
        sys.exit(1)
