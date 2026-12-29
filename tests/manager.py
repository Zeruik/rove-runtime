#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Black-box manager checks. Only test-created paths inside build/manager-* are mutated."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WIN = os.name == "nt"
SUFFIX = ".exe" if WIN else ""
APP = "bin/rove-runtime" + SUFFIX
MANAGER = "bin/rove-manage" + SUFFIX
NOTIFY = "bin/rove-notify" + SUFFIX
WORKER = "bin/rove-worker" + SUFFIX
DELIVERY = "bin/rove-delivery" + SUFFIX
PROGRAMS = (APP, MANAGER, NOTIFY, WORKER, DELIVERY, "bin/rove-preview" + SUFFIX)
OLD = "0.1.0-alpha.1"
NEW = "0.1.0-alpha.6"
OLD_HASH = ("3e479ad9a5d45b696086c156b8874f2a4bb995e25813803657000480ffc04684"
            if WIN else "4cf749e2559f43e633991462ba0a01c648d6d8f7558597d0515d9471cca888a3")
checks = 0


def check(condition, label):
    global checks
    if not condition:
        raise AssertionError(label)
    checks += 1


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lines(files):
    return "".join(sha(data) + "  " + key + "\n"
                   for key, data in sorted(files.items()) if key != "SHA256SUMS").encode("ascii")


def release(files, version):
    result = dict(files)
    result["VERSION"] = (version + "\n").encode("ascii")
    result["SHA256SUMS"] = lines(result)
    return result


def archive(path, version):
    src = path.resolve(strict=True)
    check(src.is_relative_to(ROOT / "build") or src.is_relative_to(ROOT / "dist"), "archive scope")
    if version == OLD:
        check(sha(src.read_bytes()) == OLD_HASH, "old release archive pin")
    stem = f"rove-runtime-{version}-" + ("windows" if WIN else "linux") + "-x86_64"
    check(src.name == stem + (".zip" if WIN else ".tar.gz"), "archive name and OS")
    files = {}

    def member(name, size, data):
        prefix = stem + "/"
        rel = name[len(prefix):]
        if (not name.startswith(prefix) or not re.fullmatch(r"[A-Za-z0-9_./-]+", rel)
                or any(p in ("", ".", "..") for p in rel.split("/")) or rel in files
                or size != len(data) or size > 16 * 1024 * 1024):
            raise ValueError("unexpected package member")
        files[rel] = data

    if WIN:
        with zipfile.ZipFile(src) as package:
            for info in package.infolist():
                member(info.filename, info.file_size, package.read(info))
    else:
        with tarfile.open(src, "r:gz") as package:
            for info in package:
                if not info.isfile():
                    raise ValueError("non-regular member")
                if info.name in (stem + "/" + key for key in PROGRAMS):
                    check(info.mode == 0o755, "executable permissions")
                member(info.name, info.size, package.extractfile(info).read())
    check(files["SHA256SUMS"] == lines(files), "independent archive hashes")
    check(files["VERSION"].decode() == version + "\n", "archive version")
    return files


def write_image(base, files):
    base.mkdir()
    for key, data in files.items():
        dest = base / key
        if not dest.resolve().is_relative_to(base.resolve()):
            raise ValueError("test destination")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as out:
            out.write(data)
        if key in PROGRAMS and not WIN and not os.access(dest, os.X_OK):
            dest.chmod(0o700)
    return base


def snapshot(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file()}


@contextmanager
def directory_link(path, target):
    junction = False
    try:
        path.symlink_to(target, target_is_directory=True)
    except OSError:
        if not WIN:
            raise
        import _winapi
        _winapi.CreateJunction(str(target), str(path))
        junction = True
    try:
        yield
    finally:
        if junction:
            path.rmdir()
        else:
            path.unlink()


class Exercise:
    def __init__(self, exe, work, before, after):
        self.exe = exe
        self.base = work
        self.before = before
        self.after = after
        self.old = write_image(work / "source one", before)
        self.new = write_image(work / "升级 package", after)
        self.root = work / "私有目录 % & (test)"
        self.user = work / "personal"
        self.user.mkdir()
        self.marker = self.user / "留存.rvr"
        self.marker.write_bytes(b"private-example")

    def command(self, *args, good=True, error=None, exe=None):
        result = subprocess.run([exe or self.exe, *args], cwd=self.base,
                                capture_output=True, timeout=90)
        check(not result.stderr and len(result.stdout.splitlines()) == 1, "one JSON line")
        raw = result.stdout.decode("ascii")
        out = json.loads(raw)
        check(out.get("ok") is good and (result.returncode == 0) == good,
              (args[0] if args else "no arguments", out))
        check(all(isinstance(out.get(key), str) for key in ("current", "previous", "error")),
              "result contract")
        check(all(key not in raw for key in ("private-example", self.base.name, "source one")),
              "path-free response")
        if not good:
            check(re.fullmatch("[a-z0-9_]+", out["error"]), "bounded diagnostic")
            if error:
                check(out["error"] == error, (error, out["error"]))
        return out

    def call(self, op, source=None, *, root=None, **kwargs):
        args = [op, "--root", root or self.root]
        if source:
            args.extend(["--source", source])
        return self.command(*args, **kwargs)

    def state(self, current, previous="", *, root=None):
        data = self.call("status", root=root)
        check((data["current"], data["previous"]) == (current, previous), "state order")
        return data

    def image(self, version):
        return self.root / "versions" / version

    def negative_inputs(self):
        self.state("")
        check(not self.root.exists(), "status cannot initialize")
        for args in ([], ["install", "--root", self.root], ["erase", "--root", self.root],
                     ["status", "--root", ""], ["install", "--source", self.new, "--source", self.old],
                     ["verify", "--source", self.new], ["uninstall", "--root", self.root, "--force", "1"]):
            self.command(*args, good=False, error="usage")
        self.call("install", self.old, root=self.old, good=False, error="overlap")
        self.call("install", self.old, root=self.old / "child", good=False, error="overlap")
        self.call("install", self.old, root=self.base, good=False, error="overlap")
        self.call("install", self.old, root=self.user / ".." / "ambiguous", good=False)
        self.call("install", self.user / ".." / self.old.name, good=False)
        self.call("install", self.old, root=self.user, good=False, error="foreign_root")
        self.call("uninstall", root=self.user, good=False)
        self.call("install", self.old, root=self.base / "nul.txt", good=False)
        self.call("install", self.old, root=self.base / "trailing.", good=False)
        self.call("install", self.old, root=self.base / "name:stream", good=False)
        with directory_link(self.base / "source-link", self.old):
            self.call("install", self.base / "source-link", good=False)
        with directory_link(self.base / "dest-link", self.user):
            self.call("install", self.old, root=self.base / "dest-link" / "nested", good=False)
        check(not (self.user / "nested").exists(), "no traversal through parent")
        self.call("install", self.old, root=self.base / "source" / ".." / "destination", good=False)
        fake = self.base / "invalid"
        fake.mkdir()
        index = fake / "SHA256SUMS"
        first = "0" * 64 + "  "
        for name in ("../leak", "a/../b", "a/./b", "/absolute", "a//b", "A:/path",
                     "name\\file", ".git/config", ".rove/current", "trailing.",
                     "CON.out", "lpt1", "file:stream", "SHA256SUMS", "sha256sums",
                     "a\nfake", "prefix/", "n" * 101, "hidden\x00name"):
            index.write_bytes((first + name + "\n").encode())
            self.call("install", fake, good=False)
        for names in (["a", "a"], ["a", "A"], ["A", "a"], ["A/one", "a/two"],
                      ["file", "file/x"], ["file/x", "file"], ["b", "a"]):
            index.write_bytes("".join(first + name + "\n" for name in names).encode())
            self.call("install", fake, good=False)
        for invalid in (b"", b"0" * 64 + b" x\n", b"A" * 64 + b"  x\n",
                        b"x" * 64 + b"  x\n", b"0" * 64 + b"  x"):
            index.write_bytes(invalid)
            self.call("install", fake, good=False)
        bad = self.base / "bad-version"
        malformed = write_image(bad, release(self.before, "0.1.0-alpha.01"))
        self.call("install", malformed, good=False, error="version")
        wrong = dict(self.before)
        wrong[APP] = b"invalid" * 32
        wrong_arch = write_image(self.base / "arch", release(wrong, OLD))
        self.call("install", wrong_arch, good=False, error="package_arch")
        missing = dict(self.after)
        del missing[NOTIFY]
        self.call("install", write_image(self.base / "missing-notify", release(missing, NEW)),
                  good=False, error="package_notify")
        # Keep these invalid images small even when exercising two full archives.
        essentials = ("LICENSE", "NOTICE", "README.md", "tools/verify.py", "site/index.html", APP)
        for name, error in ((NOTIFY, "package_notify"), (WORKER, "package_worker"),
                            (DELIVERY, "package_delivery")):
            legacy = {k:self.before[k] for k in (*essentials, MANAGER, "RoveSetup.exe", NOTIFY)
                      if k in self.before}
            if name in legacy:
                del legacy[name]
            else:
                legacy[name] = self.after[name]
            self.call("install", write_image(self.base / ("legacy-"+error), release(legacy, OLD)),
                      good=False, error=error)
            if name == NOTIFY:
                continue
            required = {k:self.after[k] for k in (*essentials, MANAGER, "RoveSetup.exe",
                                                   NOTIFY, WORKER, DELIVERY) if k in self.after}
            del required[name]
            self.call("install", write_image(self.base / ("missing-"+error), release(required, NEW)),
                      good=False, error=error)
            required[name] = b"invalid"*32
            self.call("install", write_image(self.base / ("arch-"+error), release(required, NEW)),
                      good=False, error="package_arch")
        fake_admin = self.base / "reserved"
        (fake_admin / ".ROVE").mkdir(parents=True)
        self.call("install", self.old, root=fake_admin, good=False, error="reserved_alias")
        check(not self.root.exists(), "invalid packages leave destination untouched")
        check(self.marker.read_bytes() == b"private-example", "foreign contents retained")
        check(snapshot(self.old) == self.before, "source intact")

    def lifecycle(self, run_old, run_new):
        self.call("install", self.old)
        self.state(OLD)
        installed = self.image(OLD)
        check(snapshot(installed) == self.before, "all installed bytes match original")
        if run_old:
            check(subprocess.check_output([installed / APP, "version"], timeout=20,
                                          cwd=installed).decode().strip() == OLD, "old runtime launch")
        self.call("verify")
        self.call("install", self.old, good=False, error="already_installed")
        self.call("rollback", good=False, error="no_previous")
        self.call("update", self.old, good=False, error="not_newer")
        self.call("update", installed, good=False, error="overlap")
        with (self.root / ".rove" / "owner").open("r+b") as handle:
            if not WIN:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.call("status", good=False, error="busy_or_invalid_owner")

        guide = self.new / "README.md"
        guide.write_bytes(b"truncated")
        rejected = self.call("update", self.new, good=False, error="content_mismatch")
        check(rejected["current"] == OLD, "failed update reports active version")
        guide.write_bytes(self.after["README.md"])
        foreign = self.new / "not listed"
        foreign.write_bytes(b"foreign")
        self.call("update", self.new, good=False)
        foreign.unlink()
        with directory_link(self.new / "linked", self.user):
            self.call("update", self.new, good=False)
        shared = self.base / "shared"
        os.link(guide, shared)
        self.call("update", self.new, good=False)
        shared.unlink()
        self.state(OLD)
        check(not self.image(NEW).exists(), "failed preflight creates no version")
        self.image(NEW).mkdir()
        self.call("update", self.new, good=False, error="occupied")
        self.image(NEW).rmdir()
        self.call("update", self.new)
        self.state(NEW, OLD)
        self.call("verify")
        check(snapshot(self.image(NEW)) == self.after, "new image bytes")
        if run_new:
            check(subprocess.check_output([self.image(NEW) / APP, "version"], timeout=20,
                                          cwd=self.image(NEW)).decode().strip() == NEW,
                  "new runtime launch")
            notify = self.image(NEW) / NOTIFY
            check(subprocess.check_output([notify, "--version"], timeout=15,
                                          cwd=self.image(NEW)).splitlines()[:1] == [NEW.encode()],
                  "installed notify version")
            for name in (WORKER, DELIVERY):
                info = subprocess.check_output([self.image(NEW) / name, "--version"], timeout=15,
                                               cwd=self.image(NEW)).splitlines()
                check(info == [NEW.encode(), b"TechABJ <zeruik@qq.com>"], "installed "+name)
            check(b"TechABJ <zeruik@qq.com>" in subprocess.check_output(
                [notify, "--help"], timeout=15, cwd=self.image(NEW)), "installed notify help")
        if sha(self.after[MANAGER]) == sha(self.exe.read_bytes()):
            self.call("verify", exe=self.image(NEW) / MANAGER)
            if WIN:
                self.call("uninstall", exe=self.image(NEW) / MANAGER,
                          good=False, error="manager_in_use")
                self.call("verify")
        self.call("update", self.old, good=False, error="not_newer")
        marker = self.root / ".rove" / "current"
        saved = marker.read_bytes()
        marker.write_bytes(saved[:-4])
        self.call("uninstall", good=False)
        marker.write_bytes(saved)
        check(snapshot(installed) == self.before, "corrupt state does not remove application")
        old_guide = installed / "README.md"
        old_guide.write_bytes(b"edited")
        self.call("rollback", good=False, error="content_mismatch")
        self.state(NEW, OLD)
        old_guide.write_bytes(self.before["README.md"])
        self.call("rollback")
        self.state(OLD, NEW)
        self.call("verify")
        check(snapshot(installed) == self.before, "rollback restored legacy layout")
        self.call("update", self.new)
        self.state(NEW, OLD)
        current_guide = self.image(NEW) / "README.md"
        current_guide.write_bytes(b"needs rollback")
        self.call("verify", good=False)
        self.call("rollback")
        self.call("verify")
        self.call("rollback", good=False, error="content_mismatch")
        current_guide.write_bytes(self.after["README.md"])
        self.call("rollback")
        self.state(NEW, OLD)
        check(snapshot(self.new) == self.after, "upgrade source unchanged")
        result = self.call("uninstall")
        check(result["preserved"] == 0 and not self.root.exists(), "clean uninstall")
        self.state("")

    def preserve(self, tiny):
        self.root.mkdir()
        self.call("install", tiny)
        current = self.image(NEW)
        user = self.root / ".rove-windows"
        user.mkdir()
        info = user / "options.txt"
        info.write_bytes(b"desktop-owned")
        extras = current / "user"
        extras.mkdir()
        note = extras / "book.md"
        note.write_bytes(b"user extra")
        guide = current / "README.md"
        guide.write_bytes(b"user edit")
        side = current / "NOTICE"
        linked = self.base / "linked-notice"
        os.link(side, linked)
        if WIN:
            Path(str(current / "LICENSE") + ":saved").write_bytes(b"user stream")
        with directory_link(current / "side-link", self.user):
            self.call("verify", good=False)
            result = self.call("uninstall")
            check(result["preserved"] >= 4, "opaque, linked and edited items reported")
        check(guide.read_bytes() == b"user edit" and note.read_bytes() == b"user extra",
              "user edits and additions retained")
        check(side.is_file() and linked.is_file(), "hard link preserved")
        check(info.read_bytes() == b"desktop-owned", "foreign integration never modified")
        check(self.marker.read_bytes() == b"private-example", "outside data preserved")
        check(not (current / APP).exists(), "unmodified application removed")
        if WIN:
            check(Path(str(current / "LICENSE") + ":saved").read_bytes() == b"user stream",
                  "alternate stream retained")
        self.state("")
        self.call("install", tiny, good=False, error="foreign_root")

        altered = self.base / "changed manifest"
        self.call("install", tiny, root=altered)
        tree = altered / "versions" / NEW
        (tree / "user.rvr").write_bytes(b"extra")
        (tree / "SHA256SUMS").write_bytes(lines(snapshot(tree)))
        self.call("verify", root=altered, good=False, error="manifest_changed")
        before = snapshot(tree)
        removed = self.call("uninstall", root=altered)
        check(removed["preserved"] > 0 and snapshot(tree) == before,
              "edited manifest cannot claim new files")

        existing = self.base / "empty"
        existing.mkdir()
        self.call("install", tiny, root=existing)
        self.call("uninstall", root=existing)
        check(existing.is_dir() and not any(existing.iterdir()), "preexisting empty directory kept")
        long_root = self.base / ("a" * 87) / ("b" * 86) / ("c" * 88)
        check(len(str(long_root)) > 260, "long path coverage")
        self.call("install", tiny, root=long_root)
        self.call("verify", root=long_root)
        self.call("uninstall", root=long_root)

    def interrupt(self, before, after):
        root = self.base / "interrupt"
        source = write_image(self.base / "restart-old", before)
        rebuild = dict(after)
        for i in range(160):
            rebuild[f"fixtures/record-{i:03}.txt"] = bytes([i]) * 4096
        pack = write_image(self.base / "restart-new", release(rebuild, NEW))
        self.call("install", source, root=root)
        state = root / ".rove" / "current"
        stage = root / "versions" / NEW

        def cut(args, ready):
            # Only this test's own child can be stopped. Wait for an observable
            # commit boundary instead of hoping a fixed sleep hits the window.
            with subprocess.Popen([self.exe, *args], cwd=self.base,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                try:
                    until = time.monotonic() + 60
                    while time.monotonic() < until and p.poll() is None:
                        if ready():
                            p.kill()
                            p.communicate(timeout=10)
                            check(p.returncode != 0, "process interrupted")
                            return
                        time.sleep(0.001)
                    raise AssertionError("missed interruption window")
                finally:
                    if p.poll() is None:
                        p.kill()
                        p.communicate(timeout=10)

        cut(["update", "--source", pack, "--root", root],
            lambda: (stage / "fixtures" / "record-005.txt").exists())
        check(self.state(OLD, root=root)["pending"] == NEW, "old pointer intact at interruption")
        self.call("verify", root=root)
        self.call("rollback", root=root, good=False, error="update_in_progress")
        self.call("update", self.new, root=root, good=False, error="different_pending_package")
        self.call("update", pack, root=root)
        check(self.state(NEW, OLD, root=root)["pending"] == "", "resumed update")
        self.call("verify", root=root)
        active_size = state.stat().st_size
        def removal_started():
            # Windows opens can contend with the atomic replacement itself.
            # On Linux verify the journal contents before interrupting our child.
            try:
                if WIN:
                    return state.stat().st_size > active_size
                raw = state.read_bytes()
            except FileNotFoundError:
                # A lookup during replacement or after completion is not proof.
                # cut() still fails if no positive boundary is ever observed.
                return False
            lines = raw.splitlines(keepends=True)
            return (len(lines) >= 7 and lines[0] == b"ROVE-STATE-1 linux-x86_64\n"
                    and lines[1:5] == [(NEW+"\n").encode(), (OLD+"\n").encode(),
                                       b"\n", b"removing\n"]
                    and lines[-1] == (sha(b"".join(lines[:-1]))+"\n").encode())
        cut(["uninstall", "--root", root], removal_started)
        check(self.state(NEW, OLD, root=root)["removing"], "removal journal")
        self.call("verify", root=root, good=False, error="removal_in_progress")
        self.call("uninstall", root=root)
        self.state("", root=root)
        check(not (root / "versions").exists(), "interrupted removal completed")


def main():
    global OLD, OLD_HASH
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True)
    parser.add_argument("--old", type=Path, help="reviewed previous release archive (default alpha.1)")
    parser.add_argument("--new", type=Path, help="reviewed candidate alpha.6 archive")
    parser.add_argument("--runtime", type=Path, help="trusted local build to check against --new")
    previous = parser.add_mutually_exclusive_group()
    previous.add_argument("--from-alpha2", action="store_true", help="use pinned alpha.2 as previous release")
    previous.add_argument("--from-alpha3", action="store_true", help="use pinned alpha.3 as previous release")
    previous.add_argument("--from-alpha4", action="store_true", help="use pinned alpha.4 as previous release")
    previous.add_argument("--from-alpha5", action="store_true", help="use pinned alpha.5 as previous release")
    args = parser.parse_args()
    if (args.from_alpha2 or args.from_alpha3 or args.from_alpha4 or args.from_alpha5) and not args.old:
        parser.error("supply --old for the selected previous release")
    if args.from_alpha5:
        OLD = "0.1.0-alpha.5"
        OLD_HASH = ("5de1090088c0437c2e1a2fb9b90d090ad60975ef0650a56badcc44394683b1c1"
                    if WIN else "13991e0e8bc2241d7ded0550a5b3772e7abf1a82dfc34eea46995a36c35e6b94")
    if args.from_alpha4:
        OLD = "0.1.0-alpha.4"
        OLD_HASH = ("790e532eddafcea9a154564cddeff03ee44888da3cec4dbb4f92c24b19d45a5e"
                    if WIN else "b392030f00c310d3e3f888d270344f23e8ebc7add5febdefe4687805b4f3a983")
    if args.from_alpha3:
        OLD = "0.1.0-alpha.3"
        OLD_HASH = ("735452b98111fd517c349a0db0c939643df747cf2bd603860d6b38fe26082576"
                    if WIN else "7c8a0238af09e164d0bbc3311a6bd0eda191649e669d58f5dca7c63cbeb7e8b2")
    if args.from_alpha2:
        OLD = "0.1.0-alpha.2"
        OLD_HASH = ("9e9dea1ac2516e830678e39f305c246e8fa19633b169405139bd8c60628e9ee7"
                    if WIN else "be2e228cd3a4aa62f73817c2a6009007ad912cd4589bf84e20e3c0de57fc7c26")
    exe = args.exe.resolve(strict=True)
    build = (ROOT / "build").resolve(strict=True)
    check(build.parent == ROOT and exe.is_relative_to(build) and exe.is_file(), "build scope")
    # Synthetic packages reuse only the format of the platform executable.
    # The placeholder is never executed as a runtime. Actual launch checks
    # require a pinned release or a byte-identical approved local build.
    binary = exe.read_bytes()
    minimal = {"LICENSE": b"test", "NOTICE": b"simulation", "README.md": b"instructions",
               "tools/verify.py": b"# fixture", "site/index.html": b"<p>test</p>", APP: binary}
    old = release(minimal, OLD)
    minimal[MANAGER] = binary
    if WIN:
        minimal["RoveSetup.exe"] = binary
    if args.from_alpha2 or args.from_alpha3 or args.from_alpha4:
        old = release(minimal, OLD)
    minimal[NOTIFY] = binary
    if args.from_alpha5:
        old = release(minimal, OLD)
    minimal[WORKER] = minimal[DELIVERY] = binary
    new = release(minimal, NEW)
    before = archive(args.old, OLD) if args.old else old
    after = archive(args.new, NEW) if args.new else new
    if args.runtime:
        app = args.runtime.resolve(strict=True)
        check(args.new and app.is_relative_to(build) and app.read_bytes() == after[APP],
              "runtime matches approved build")
        for name in (NOTIFY, WORKER, DELIVERY):
            client = app.with_name(Path(name).name)
            check(not client.is_symlink() and client.resolve(strict=True).parent == app.parent
                  and client.read_bytes() == after[name], name+" matches approved build")
    with tempfile.TemporaryDirectory(dir=build, prefix="manager-check-") as name:
        work = Path(name)
        test = Exercise(exe, work, before, after)
        test.negative_inputs()
        test.lifecycle(bool(args.old), bool(args.runtime))
        tiny = write_image(work / "tiny", new)
        test.preserve(tiny)
        test.interrupt(old, new)
    print(json.dumps({"platform": sys.platform, "checks": checks, "manager": "passed",
                      "old_archive": bool(args.old), "candidate_archive": bool(args.new),
                      "runtime_relaunch": bool(args.runtime), "interruption": ["update", "uninstall"]}))


if __name__ == "__main__":
    main()
