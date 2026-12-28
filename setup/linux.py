#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Opt-in Linux launchers for the offline inspector. No package or MIME changes."""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys

APP = "rove-runtime"
ENTRY = "io.github.Zeruik.RoveRuntime.desktop"
STATE = "desktop-v1.json"
ASSETS = {"manager", "helper", "icon"}
KINDS = {"menu", "autostart", "desktop"}
MAX_FILE = 16 * 1024 * 1024


class Refused(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Refused(message)


def absolute(value):
    require(isinstance(value, str) and value.startswith("/") and not value.startswith("//")
            and ".." not in Path(value).parts and Path(value) != Path("/")
            and value.isprintable(), "use absolute paths without controls or parent traversal")
    return Path(value)


def sha(data):
    return hashlib.sha256(data).hexdigest()


@contextlib.contextmanager
def directory(path, create=False):
    """Anchor each lookup in the parent directory. Never traverse a symlink."""
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open("/", flags)
    try:
        trusted = True
        for part in path.parts[1:]:
            parent = os.fstat(fd)
            try:
                child = os.open(part, flags, dir_fd=fd)
            except FileNotFoundError:
                if not create:
                    raise
                require(trusted, "unsafe writable ancestor")
                os.mkdir(part, 0o700, dir_fd=fd)
                child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
            info = os.fstat(fd)
            # A private, user-owned mount is a fresh permission boundary.
            if info.st_dev != parent.st_dev and info.st_uid == os.geteuid() and not info.st_mode & 0o077:
                trusted = True
            trusted = trusted and info.st_uid in (0, os.geteuid()) and (
                not info.st_mode & 0o022 or (info.st_uid == 0 and info.st_mode & stat.S_ISVTX))
        require(trusted and os.fstat(fd).st_uid == os.geteuid(),
                "unsafe path ownership or permissions")
        yield fd
    finally:
        os.close(fd)


def read_at(fd, name, limit=MAX_FILE):
    handle = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    with os.fdopen(handle, "rb") as source:
        info = os.fstat(handle)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid()
                and info.st_nlink == 1 and not info.st_mode & 0o022
                and 0 < info.st_size <= limit, "unsafe file type, owner, links, mode or size")
        data = source.read(limit + 1)
        require(len(data) == info.st_size, "file changed while reading")
        return data


def write_at(fd, name, data, mode=0o600, replace=False):
    """Only the private, locked manifest may be replaced."""
    tmp = ".rove-" + secrets.token_hex(16)
    out = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW,
                  mode, dir_fd=fd)
    try:
        with os.fdopen(out, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if replace:
            os.replace(tmp, name, src_dir_fd=fd, dst_dir_fd=fd)
        else:
            os.link(tmp, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp, dir_fd=fd)
    os.fsync(fd)


def checked_file(path, digest):
    with directory(path.parent) as fd:
        require(sha(read_at(fd, path.name)) == digest, "managed file changed")


def active(manager, root):
    """Delegate selection and package integrity to the trusted native manager."""
    proc = subprocess.run([manager, "verify", "--root", root], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30,
                          env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
    require(proc.returncode == 0, "installation verification failed")
    result = json.loads(proc.stdout)
    current = result.get("current") if isinstance(result, dict) else None
    require(isinstance(current, str) and result.get("ok") is True
            and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-z]+\.[0-9]+)?", current),
            "invalid version response")
    version = root/"versions"/current
    for leaf in ("bin/rove-runtime", "site/index.html", "brand/icon-256.png"):
        target = version/leaf
        require(target.is_file() and target.resolve(strict=True) == target,
                "missing or redirected installed content")
    return current, version


def quote_arg(path):
    # Desktop entry string escaping precedes Exec tokenization and field expansion.
    quoted = "".join("\\" + c if c in '"\x60$\\' else c for c in str(path))
    return '"' + quoted.replace("\\", "\\\\").replace("%", "%%") + '"'


def launcher(paths, registration):
    python = absolute(registration["python"])
    command = quote_arg(python) + " -I -B " + quote_arg(paths["helper"]) + " open"
    icon = str(paths["icon"]).replace("\\", "\\\\")
    return (
        "[Desktop Entry]\nType=Application\nVersion=1.0\n"
        "Name=Rove Runtime\nComment=Open the offline simulation inspector\n"
        "Comment[zh_CN]=打开本地仿真记录查看器\n"
        f"Exec={command}\nIcon={icon}\n"
        "Terminal=false\nCategories=Science;Education;\n"
        "StartupNotify=false\n"
        f"X-Rove-Registration={registration['id']}\n"
    ).encode("utf-8")


class Layout:
    def __init__(self):
        home = absolute(os.environ.get("HOME"))

        def xdg(key, default):
            return absolute(os.environ.get("XDG_" + key + "_HOME") or str(home/default))

        self.data = xdg("DATA", ".local/share")
        self.config = xdg("CONFIG", ".config")
        self.state = xdg("STATE", ".local/state")/APP
        base = self.data/APP/"desktop-v1"
        self.paths = {"manager": base/"rove-manage", "helper": base/"linux.py",
                      "icon": base/"icon-256.png", "menu": self.data/"applications"/ENTRY,
                      "autostart": self.config/"autostart"/ENTRY}
        self.locations = [str(self.data), str(self.config)]

    def desktop(self, dest):
        path = absolute(dest)/ENTRY
        require(path not in (self.paths["menu"], self.paths["autostart"]),
                "desktop destination overlaps another entry")
        self.paths["desktop"] = path

    def load(self, fd):
        try:
            raw = read_at(fd, STATE, 8192)
        except FileNotFoundError:
            return None
        meta = json.loads(raw)
        fields = {"schema", "root", "xdg", "desktop", "files", "python", "id"}
        require(isinstance(meta, dict) and set(meta) == fields and type(meta["schema"]) is int
                and meta["schema"] == 1 and meta["xdg"] == self.locations
                and isinstance(meta["id"], str) and re.fullmatch("[a-f0-9]{32}", meta["id"]),
                "unknown registration or XDG paths changed")
        absolute(meta["root"])
        files = meta["files"]
        require(isinstance(files, dict) and ASSETS < set(files) <= ASSETS | KINDS
                and all(isinstance(v, str) and re.fullmatch("[a-f0-9]{64}", v)
                        for v in files.values()), "invalid registration")
        if "desktop" in files:
            self.desktop(meta["desktop"])
        else:
            require(meta["desktop"] is None, "invalid desktop destination")
        expected = sha(launcher(self.paths, meta))
        require(all(files[name] == expected for name in set(files) & KINDS),
                "entry does not match the registration")
        return meta


def protect_installation(root, layout):
    # Desktop files must never be published into versioned content or the
    # manager's private journals, even under user-supplied XDG overrides.
    for target in [layout.state, *layout.paths.values()]:
        require(not any(target.is_relative_to(root/name) for name in ("versions", ".rove")),
                "keep desktop registration outside managed versions and journals")


def save(fd, meta, replace):
    if meta is None:
        os.unlink(STATE, dir_fd=fd)
        os.fsync(fd)
    else:
        raw = json.dumps(meta, ensure_ascii=False, sort_keys=True).encode()
        require(len(raw) <= 8192, "registration paths too long")
        write_at(fd, STATE, raw, replace=replace)


def remove_owned(path, digest):
    try:
        with directory(path.parent) as fd:
            if sha(read_at(fd, path.name)) != digest:
                return False
            os.unlink(path.name, dir_fd=fd)
            os.fsync(fd)
            return True
    except FileNotFoundError:
        return True
    except (OSError, Refused):
        return False


def disable(fd, layout, meta, selected):
    files = meta["files"]
    remove = set(files) & selected
    if not (set(files) & KINDS) - remove:
        remove |= ASSETS
    # Refuse before unlinking anything if an entry is no longer ours.
    for name in sorted(remove):
        try:
            checked_file(layout.paths[name], files[name])
        except FileNotFoundError:
            pass
        except (Refused, OSError):
            raise Refused("preserved changed or inaccessible " + name + ", move aside and retry")
    for name in sorted(remove, key=lambda k: (k in ASSETS, k)):
        require(remove_owned(layout.paths[name], files[name]), "removal interrupted, retry")
    for name in remove:
        del files[name]
    if "desktop" not in files:
        meta["desktop"] = None
    if remove:
        save(fd, meta if files else None, True)
    return {"entries": sorted(set(files) & KINDS)}


def enable(fd, layout, old, args, selected):
    paths = layout.paths
    root = absolute(args.root)
    require(root.is_dir() and root.resolve(strict=True) == root, "invalid installation root")
    files = {} if old is None else old["files"].copy()
    meta = (dict(old) if old else dict(schema=1, root=str(root), xdg=layout.locations,
                                        python=sys.executable, id=secrets.token_hex(16)))
    payload = {}
    if old:
        require(old["root"] == str(root), "disable the existing registration before changing roots")
        for name, digest in files.items():
            checked_file(paths[name], digest)
        if args.manager:
            supplied = absolute(args.manager)
            require(supplied.is_file() and supplied.resolve(strict=True) == supplied
                    and 0 < supplied.stat().st_size <= MAX_FILE
                    and sha(supplied.read_bytes()) == files["manager"],
                    "disable all entries before replacing the trusted manager")
        manager = paths["manager"]
    else:
        package = Path(__file__).resolve().parents[1]
        manager = absolute(args.manager) if args.manager else package/"bin"/"rove-manage"
        require(manager.is_file() and manager.resolve(strict=True) == manager
                and 0 < manager.stat().st_size <= MAX_FILE and os.access(manager, os.X_OK),
                "supply a trusted executable rove-manage from the Linux archive")
        payload["manager"] = manager.read_bytes()
        payload["helper"] = Path(__file__).read_bytes()
    current, version = active(manager, root)
    if not old:
        payload["icon"] = (version/"brand"/"icon-256.png").read_bytes()
    if args.desktop:
        layout.desktop(args.desktop)
        if "desktop" in files:
            require(str(paths["desktop"].parent) == old["desktop"],
                    "disable the current desktop entry before moving it")
    protect_installation(root, layout)
    for name in sorted(selected - files.keys()):
        payload[name] = launcher(paths, meta)
    for name, data in payload.items():
        path = paths[name]
        with directory(path.parent, create=name != "desktop") as dest:
            try:
                os.stat(path.name, dir_fd=dest, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise Refused("preserved existing " + name)
        files[name] = sha(data)
    if payload:
        desktop = str(paths["desktop"].parent) if "desktop" in files else None
        meta.update(desktop=desktop, files=files)
        # Reserve ownership first so interrupted registrations can be disabled safely.
        save(fd, meta, old is not None)
        made = []
        try:
            for name, data in payload.items():
                path = paths[name]
                with directory(path.parent) as dest:
                    mode = 0o700 if name in ("manager", "desktop") else 0o600
                    write_at(dest, path.name, data, mode)
                made.append(name)
                if name == "manager":
                    checked_file(path, files[name])
                    require(active(path, root)[0] == current, "active version changed during setup")
        except (Exception, KeyboardInterrupt):
            # Unlink only confirmed writes. An interrupted write may have already
            # committed its data, so keep a recoverable manifest if uncertain.
            cleaned = [remove_owned(paths[n], files[n]) for n in reversed(made)]
            missing = all(not os.path.lexists(paths[n]) for n in payload)
            if all(cleaned) and missing:
                save(fd, old, True)
            raise
    return {"entries": sorted(set(files) & KINDS), "current": current}


def inspect_registration(layout, meta, launch):
    for name, digest in meta["files"].items():
        checked_file(layout.paths[name], digest)
    current, version = active(layout.paths["manager"], absolute(meta["root"]))
    if launch:
        require(os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY"), "graphical session required")
        opener = ["/usr/bin/gio", "open"] if os.access("/usr/bin/gio", os.X_OK) else ["/usr/bin/xdg-open"]
        require(os.access(opener[0], os.X_OK), "no supported local file opener")
        result = subprocess.run([*opener, (version/"site"/"index.html").as_uri()],
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=20)
        require(result.returncode == 0, "viewer dispatch failed")
    return {"entries": sorted(set(meta["files"]) & KINDS), "current": current}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    add = commands.add_parser("enable", allow_abbrev=False, help="add only selected integrations")
    add.add_argument("--root", required=True, help="absolute managed installation root")
    add.add_argument("--manager", help="trusted native rove-manage path for first registration")
    add.add_argument("--desktop", metavar="EXISTING_DIR")
    remove = commands.add_parser("disable", allow_abbrev=False, help="remove selected integrations")
    remove.add_argument("--desktop", action="store_true")
    remove.add_argument("--all", action="store_true")
    for cmd in (add, remove):
        cmd.add_argument("--menu", action="store_true")
        cmd.add_argument("--autostart", action="store_true")
    commands.add_parser("status", help="check entry hashes and the active installation")
    commands.add_parser("open", help="verify and dispatch the offline inspector")
    args = parser.parse_args()
    require(sys.platform == "linux" and sys.version_info >= (3, 10)
            and os.getuid() == os.geteuid() != 0, "run as an ordinary Linux user with Python 3.10+")
    os.umask(0o077)
    selected = {k for k in KINDS if getattr(args, k, None)}
    if getattr(args, "all", False):
        selected = KINDS
    if args.action in ("enable", "disable"):
        require(selected, "select at least one entry explicitly")
    layout = Layout()
    create = args.action == "enable"
    if create:
        # Check before creating even the per-user state directory.
        if args.desktop:
            layout.desktop(args.desktop)
        protect_installation(absolute(args.root), layout)
    with contextlib.ExitStack() as stack:
        try:
            fd = stack.enter_context(directory(layout.state, create=create))
        except FileNotFoundError:
            require(args.action != "open", "no registered inspector")
            return {"entries": []}
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        meta = layout.load(fd)
        if meta:
            protect_installation(absolute(meta["root"]), layout)
        if create:
            return enable(fd, layout, meta, args, selected)
        if meta is None:
            require(args.action != "open", "no registered inspector")
            return {"entries": []}
        if args.action == "disable":
            return disable(fd, layout, meta, selected)
        return inspect_registration(layout, meta, args.action == "open")


if __name__ == "__main__":
    try:
        print(json.dumps({"ok": True, **main()}))
    except (Refused, OSError, ValueError, RecursionError, RuntimeError,
            subprocess.SubprocessError, KeyboardInterrupt) as exc:
        errors = {KeyboardInterrupt: "cancelled", BlockingIOError: "another operation is active",
                  FileNotFoundError: "check the installation, registration and desktop directory",
                  NotADirectoryError: "refused a redirected or invalid directory",
                  PermissionError: "check file ownership, access and executable permissions",
                  subprocess.TimeoutExpired: "verification or viewer dispatch timed out"}
        message = str(exc) if isinstance(exc, Refused) else errors.get(type(exc), type(exc).__name__)
        print(json.dumps({"ok": False, "error": message}))
        sys.exit(1)
