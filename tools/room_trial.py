# SPDX-License-Identifier: MIT
"""Offline, pinned two-generation Room SDK tutorial and rollback check."""
from pathlib import Path
import hashlib
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile

PINS = {
    "1.0.0-preview.1": "b23eda10a6108e917846e5d5b4b0082ee97d9f883b23d15068465ab31920337a",
    "1.0.0-preview.2": "7d6caf9050decc10f4261d69e0f73ecd82372f3483b9d5f84a7a0e4a529b6237",
}
# Atomic profiles, never cross-product version fields.
ROOM = ("room/1", "RPE1", "RN1", "RPJ1", "temperature/1 mC", "humidity/1 m%RH")
PROFILES = {v: (ROOM,) for v in PINS}


def _profile_row(row):
    return (type(row) in (list, tuple) and len(row) == len(ROOM) and
            all(type(field) is str for field in row))


def negotiate(writer, reader, offered):
    """Select an intact row in reader preference order, including decoded JSON arrays."""
    allowed = PROFILES.get(writer, ())
    preferred = tuple(p for p in PROFILES.get(reader, ()) if p in allowed)
    if preferred:
        matches = set()
        for row in offered:
            if not _profile_row(row):
                continue
            candidate = tuple(row)
            if candidate == preferred[0]:
                return preferred[0]
            if candidate in preferred:
                matches.add(candidate)
        for profile in preferred[1:]:
            if profile in matches:
                return profile
    raise ValueError("no reviewed common Room profile")


def check_profile(args, stream):
    """Preflight one declaration only. Never open an archive or dispatch work."""
    report = dict(scope="offline_profile", current=False, transfer=False,
                  unconfirmed="unknown", retry=False)

    def stop(reason):
        print(json.dumps(dict(report, status="stopped", reason=reason)))
        return 2

    if len(args) != 2:
        return stop("invalid_arguments")
    writer, reader = args
    if writer not in PROFILES or reader not in PROFILES:
        return stop("unknown_sdk")
    raw = stream.read(1025)
    if len(raw) > 1024:
        return stop("profile_too_large")
    try:
        row = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError):
        return stop("invalid_profile")
    if not _profile_row(row):
        return stop("invalid_profile")
    try:
        profile = negotiate(writer, reader, [row])
    except ValueError:
        return stop("no_common_profile")
    print(json.dumps(dict(report, status="match", profile=profile)))
    return 0


def need(ok, message):
    if not ok:
        raise ValueError(message)


def cli(root, *args, code=0):
    p = subprocess.run([sys.executable, "-I", "-B", "-S", "examples/room_cli.py", *args],
                       cwd=root, capture_output=True, timeout=45)
    need(p.returncode == code, f"{args[0]} exit {p.returncode}: {p.stderr[:160]!r}")
    row = json.loads(p.stdout)
    need(row["api"] == ROOM[0], "unexpected API")
    return row


def fingerprint(path):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in path.iterdir()}


def install(root, version, archive):
    data = archive.read_bytes()
    need(hashlib.sha256(data).hexdigest() == PINS[version], "unreviewed ZIP")
    with zipfile.ZipFile(io.BytesIO(data)) as kit:
        need(kit.read("VERSION").decode().strip() == version, "SDK mismatch")
        kit.extractall(root)
    exe = "profile.exe" if os.name == "nt" else "profile"
    subprocess.run(["g++", "-std=c++17", "-O2", "-Iinclude", "examples/room_profile.cpp",
                    "-o", exe], cwd=root, check=True, timeout=120)
    need(cli(root, "query")["snapshot"]["state"] == "configured", "query")
    row = cli(root, "run", "--period", "10", "--age", "9", "--change", "20", "8")
    need(row["history"] is None and not (root/"build/profile-history").exists(), "unexpected history")
    need([x["kind"] for x in row["samples"]] == [1,2]*6, "subscriptions")
    return row


def verify(paths):
    old, new = PINS
    compiler = subprocess.check_output(["g++", "-dumpfullversion"], timeout=10).decode().strip()
    bad = [ROOM[:i]+("unknown",)+ROOM[i+1:] for i in range(len(ROOM))]
    for writer, reader, profile in [(old,new,p) for p in bad]+[("future",old,ROOM),(new,"future",ROOM)]:
        try:
            negotiate(writer, reader, [profile])
        except ValueError:
            continue
        raise ValueError("unknown profile accepted")
    temp = Path.cwd()/"build"
    temp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="room-trial-", dir=temp) as tmp:
        roots = {v: Path(tmp)/v for v in PINS}
        sources = {}
        report = []
        for v, path in zip(PINS, paths):
            root = roots[v]
            ordinary = install(root, v, path)
            row = cli(root, "run", "--history", "--change", "20", "8")
            need(row["status"] == "complete" and row["values"] == [20,8], "configuration")
            sid = row["session"]
            folder = root/"build/profile-history"/sid
            sources[v] = (folder, sid, row["history"]["pin"], fingerprint(folder))
            denied = cli(root, "inspect", sid, "--pin", "0"*64, code=2)
            need(denied["status"] == "stopped" and denied["retry"] is False and
                 denied["reason"] == "pin_mismatch" and denied["unconfirmed"] == "unknown",
                 "incorrect pin did not stop")
            need(fingerprint(folder) == sources[v][3], "failed inspect wrote history")
            report.append(dict(sdk=v, sha256=PINS[v], wrong_pin=denied["reason"], plain=len(ordinary["samples"]), samples=len(row["samples"]),
                               archive_bytes=(folder/"room.rn1").stat().st_size))
        for writer, reader in [(old,new),(new,old),(old,old)]:
            negotiate(writer, reader, [bad[0], ROOM])
            src, sid, pin, before = sources[writer]
            dst = roots[reader]/"build/profile-history"/sid
            if src != dst:
                shutil.copytree(src,dst)
            seen = cli(roots[reader],"inspect",sid,"--pin",pin)
            need(seen["schema"] == ROOM[3] and seen["samples"] == 12 and
                 not seen["current"] and seen["values"] == [20,8], "history")
            fresh = cli(roots[reader],"restore",sid,"--pin",pin)
            need(fresh["session"] != sid and fresh["values"] == [20,8] and
                 len(fresh["samples"]) == 12 and fresh["status"]=="complete", "restore")
            need(before == fingerprint(src) == fingerprint(dst), "changed files")
            report.append(dict(writer=writer, reader=reader, history=12, new_session=12,
                               settings_ms=fresh["values"], unchanged=True))
        # Alter a disposable copy only. A failed check never triggers restore.
        _, sid, pin, _ = sources[old]
        copy = roots[new]/"build/profile-history"/sid/"room.rn1"
        raw = copy.read_bytes()
        need(raw.startswith(b"RN1-HISTORY"), "wire")
        copy.write_bytes(b"RN9"+raw[3:])
        err = cli(roots[new],"inspect",sid,"--pin",pin,code=2)
        need(err["status"] == "stopped" and err["retry"] is False and
             err["reason"] == "archive_mismatch" and err["unconfirmed"] == "unknown",
             "archive rejection")
        need(all(fingerprint(f)==saved for f,_,_,saved in sources.values()), "original changed")
    need(not Path(tmp).exists(), "cleanup")
    print(json.dumps(dict(platform=sys.platform, python=sys.version.split()[0], profile=ROOM,
                          gxx=compiler, sqlite=sqlite3.sqlite_version, refused_profiles=8, damaged_copy=err["reason"], runs=report, cleaned=True)))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--check-profile"]:
        sys.exit(check_profile(sys.argv[2:], sys.stdin.buffer))
    if len(sys.argv)!=3:
        sys.exit("Supply the two published Room ZIPs, preview.1 then preview.2")
    verify([Path(s) for s in sys.argv[1:]])
