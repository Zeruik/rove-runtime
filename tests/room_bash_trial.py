# SPDX-License-Identifier: MIT
"""Replay the reviewed Linux lesson in empty folders. No downloads or package changes."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from room_trial import PINS, fingerprint, need

# Review the five literal blocks before changing this constant. Never execute
# installers, arbitrary Markdown, or any block supplied by a kit.
BLOCK_SHA = "d54755d9aa39dfbbd9d67bf4707e23005ec1615bc2a9b053a40cb117887a3b44"


def lesson():
    def blocks(file):
        text = (ROOT / "docs" / file).read_text(encoding="utf-8")
        return re.findall(r"^```(\w+)\n(.*?)^```", text, re.M | re.S)

    en = blocks("START.md")
    need(len(en) == 14 and en == blocks("START.zh-CN.md"), "guide mismatch")
    approved = [en[i][1] for i in (4, 6, 10, 11, 12)]
    need(sha256("\0".join(approved).encode()).hexdigest() == BLOCK_SHA, "review Bash changes")
    return approved


def verify_zip(path, version):
    need(sha256(path.read_bytes()).hexdigest() == PINS[version], "unexpected ZIP")
    with zipfile.ZipFile(path) as kit:
        manifest = kit.read("SHA256SUMS").decode().splitlines()
        hashes = {name: h for h, name in (line.split("  ", 1) for line in manifest)}
        need(set(hashes) == set(kit.namelist()) - {"SHA256SUMS"}, "inventory")
        need(all(sha256(kit.read(n)).hexdigest() == h for n, h in hashes.items()), "file hash")
        sbom = json.loads(kit.read("SBOM.cdx.json"))
        item = sbom["metadata"]["component"]
        need(item["version"] == version and item["author"] == "TechABJ" and
             item["licenses"] == [{"license": {"id": "MIT"}}], "metadata")
        need(kit.read("LICENSE") == (ROOT / "LICENSE").read_bytes(), "license")
        need({c["name"]: c["hashes"] for c in sbom["components"]} ==
             {n: [{"alg": "SHA-256", "content": h}] for n, h in hashes.items()
              if n != "SBOM.cdx.json"}, "SBOM")
        return len(sbom["components"])


def check_run(run, captures):
    need(run["api"] == "room/1" and run["status"] == "complete" and
         run["ticks"] == 6 and run["history"] is None and run["values"] == [20, 8], "run")
    expected = []
    for seq, capture in enumerate(captures, 1):
        lag = 8 if seq == 4 else 1
        for kind, unit in ((1, "mC"), (2, "m%RH")):
            expected.append((kind, unit, seq, capture * 10**6, (capture + lag) * 10**6,
                             "late" if seq == 4 else "measurement"))
    fields = ("kind", "unit", "seq", "capture", "visible", "event")
    need([tuple(row[k] for k in fields) for row in run["samples"]] == expected, "samples")


def check_history(report, sid, pin):
    need(report["session"] == sid and report["pin"] == pin and report["schema"] == "RPJ1"
         and report["status"] == "complete" and report["samples"] == 12
         and report["values"] == [20, 8] and report["current"] is False
         and report["independentWitness"] is False and report["retry"] is False, "history")


def exercise(assets, log):
    unpack, build, history, copy, restore = lesson()
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C", "TMPDIR": str(log)}
    report = {"guide_sha256": BLOCK_SHA, "system": platform.freedesktop_os_release()["PRETTY_NAME"],
              "arch": platform.machine(), "kits": [], "handoffs": []}

    def shell(name, directory, code, expected=0, **variables):
        with (log / (name + ".out")).open("xb") as out, (log / (name + ".err")).open("xb") as err:
            run = subprocess.run(["bash", "--noprofile", "--norc", "-c", code],
                                 env={**env, **variables}, cwd=directory, timeout=120,
                                 stdin=subprocess.DEVNULL, stdout=out, stderr=err)
        (log / (name + ".exit")).write_text(str(run.returncode) + "\n")
        need(run.returncode == expected, f"{name}: exit {run.returncode}")
        stderr = (log / (name + ".err")).read_bytes()
        if expected == 1:
            need(b"FileExistsError" in stderr, "unexplained copy failure")
        else:
            need(not stderr, f"{name}: unexpected stderr")
        return (log / (name + ".out")).read_text().splitlines()

    version = shell("versions", log, r'''printf '%s\n' "$BASH_VERSION" &&
g++ -dumpfullversion &&
python3 -I -B -S -c "import sys,sqlite3; print(sys.version.split()[0],sqlite3.sqlite_version); assert sys.version_info >= (3,10)"''')
    report.update(bash=version[0], gxx=version[1], python=version[2].split()[0],
                  sqlite=version[2].split()[1])

    work = log / "room 试用"
    work.mkdir()
    source = {}
    for i, v in enumerate(PINS, 1):
        file = "rove-room-sdk-" + v + ".zip"
        local = work / file
        shutil.copyfile(assets / file, local)
        count = verify_zip(local, v)
        folder = work / f"Room{i}"
        lines = shell(f"unpack{i}", work, unpack.replace("n=2\n", f"n={i}\n", 1))
        need(lines[-1] == v, "unexpected SDK version")
        query, plain = map(json.loads, shell(f"build{i}", folder, build))
        need(query["snapshot"]["state"] == "configured", "query")
        check_run(plain, [10, 20, 40, 60, 80, 100])
        base = folder / "build/profile-history"
        need(not base.exists(), "unexpected history")
        sid, pin, inspected = shell(f"history{i}", folder, history)
        check_history(json.loads(inspected), sid, pin)
        original = base / sid
        source[i] = (folder, sid, pin, fingerprint(original))
        report["kits"].append(dict(sdk=v, bytes=local.stat().st_size, sha256=PINS[v],
                                   sbom_files=count, query="configured", history_by_default=False,
                                   archive_bytes=(original / "room.rn1").stat().st_size,
                                   plain={"measurement": 10, "late": 2, "late_seq": 4}))

    for i, j in ((1, 2), (2, 1)):
        folder, sid, pin, before = source[i]
        other = f"../Room{j}"
        spec = copy.replace("other=../Room2", "other=" + other, 1)
        original = folder / "build/profile-history" / sid
        target = source[j][0] / "build/profile-history" / sid
        first, second = map(json.loads, shell(f"copy{i}", folder, spec, sid=sid, pin=pin))
        check_history(first, sid, pin)
        need(first == second, "different historical reports")
        shell(f"collision{i}", folder, spec, 1, sid=sid, pin=pin)
        fresh, old = map(json.loads, shell(f"restore{i}", folder, restore, other=other,
                                          sid=sid, pin=pin))
        check_run(fresh, [20, 40, 60, 80, 100, 120])
        need(fresh["session"] != sid and fresh["settingsFrom"] == sid and old == first, "rollback")
        need(fingerprint(original) == before == fingerprint(target), "history changed")
        report["handoffs"].append(dict(writer=i, reader=j, original_reopened_by=i,
                                       history=first["samples"], current=first["current"],
                                       settings_ms=fresh["values"], fresh=len(fresh["samples"]),
                                       fresh_session=True, unchanged=True, collision="FileExistsError"))

    # A closed cancelled prefix is readable, but can never seed a settings restore.
    folder = source[2][0]
    cli = "python3 -I -B -S examples/room_cli.py "
    cancelled, = map(json.loads, shell("cancel", folder, cli + "run --history --cancel-after 2"))
    need(cancelled["status"] == "cancelled" and len(cancelled["samples"]) == 4, "cancel")
    sid, pin = cancelled["session"], cancelled["history"]["pin"]
    closed, = map(json.loads, shell("prefix", folder, cli + 'inspect "$sid" --pin "$pin"',
                                  sid=sid, pin=pin))
    need(closed["status"] == "closed_prefix" and closed["samples"] == 4
         and closed["current"] is False, "partial history")
    report["cancelled"] = dict(status=closed["status"], samples=closed["samples"])
    for case, session, digest in (("incomplete_session", sid, pin),
                                  ("pin_mismatch", source[1][1], source[2][2])):
        refused, = map(json.loads, shell(case, folder, cli + 'restore "$sid" --pin "$pin"',
                                        2, sid=session, pin=digest))
        need(refused == dict(api="room/1", status="stopped", reason=case,
                             unconfirmed="unknown", retry=False), "unsafe restore")
        report[case] = dict(exit=2, **refused)
    for _, key, _, expected in source.values():
        for kit, *_ in source.values():
            need(fingerprint(kit / "build/profile-history" / key) == expected, "history changed")
    shutil.rmtree(work)  # Only the disposable installation created above, on success.
    need(not work.exists(), "cleanup")
    report["temporary_kits_removed"] = True
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("assets", type=Path, help="folder containing both published Room SDK ZIPs")
    args = parser.parse_args()
    need(sys.platform == "linux", "use native Linux")
    (ROOT / "build").mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="room-bash-", dir=ROOT / "build"))
    print(f"Local logs: build/{directory.name}", file=sys.stderr)
    print(json.dumps(exercise(args.assets, directory), ensure_ascii=False, separators=(",", ":")))
