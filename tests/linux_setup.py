#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Linux XDG acceptance. All writes and simulated applications live in a fresh test home."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT/"setup"/"linux.py"
ENTRY = "io.github.Zeruik.RoveRuntime.desktop"
SANDBOX = ROOT/"build"/"linux-setup-sandbox"
PYTHON = [sys.executable, "-I", "-B"]
CHECKS = 0


def check(condition, label):
    global CHECKS
    if not condition:
        raise AssertionError(label)
    CHECKS += 1


def wait_for(path):
    end = time.monotonic() + 5
    while time.monotonic() < end:
        if path.is_file() and path.stat().st_size > 0:
            break
        time.sleep(0.05)
    check(path.is_file() and path.stat().st_size > 0, "timed out waiting for dispatch proof")


def environment(base):
    home = base/"独立 home"
    home.mkdir(mode=0o700)
    env = {"HOME": str(home), "LANG": "C.UTF-8", "PATH": "/usr/bin:/bin",
           "XDG_DATA_HOME": str(base/'用户 data 100% %u $HOME & (lab) #资料 "q" \x60a\x60 \\span'),
           "XDG_CONFIG_HOME": str(base/"配置 config"), "XDG_STATE_HOME": str(base/"状态 state"),
           "XDG_CACHE_HOME": str(base/"cache"), "XDG_RUNTIME_DIR": str(base/"runtime"),
           "XDG_DATA_DIRS": str(base/"empty-data"), "XDG_CONFIG_DIRS": str(base/"empty-config"),
           "TMPDIR": str(base/"tmp"), "GSETTINGS_BACKEND": "memory", "GIO_USE_VFS": "local",
           "GIO_USE_VOLUME_MONITOR": "unix", "DBUS_SESSION_BUS_ADDRESS": "unix:path=" + str(base/"absent")}
    for key in ("XDG_RUNTIME_DIR", "XDG_DATA_DIRS", "XDG_CONFIG_DIRS", "TMPDIR"):
        Path(env[key]).mkdir(mode=0o700)
    return env


def run(args, env, ok=True):
    proc = subprocess.run(args, cwd=env["HOME"], env=env, stdin=subprocess.DEVNULL,
                          capture_output=True, timeout=35)
    check((proc.returncode == 0) == ok, f"{Path(args[0]).name} exit {proc.returncode} " +
          repr(proc.stdout[:240]) + repr(proc.stderr[:120]))
    return proc


def invoke(env, *args, ok=True, tool=TOOL):
    proc = run([*PYTHON, tool, *args], env, ok)
    check(not proc.stderr and len(proc.stdout.splitlines()) == 1, "quiet single JSON result")
    result = json.loads(proc.stdout)
    check(result["ok"] is ok and str(ROOT).encode() not in proc.stdout, "status privacy")
    return result


def fixture(base):
    """A deliberately small manager test double for deterministic failures and invocation proofs."""
    package = base/"archive"
    (package/"bin").mkdir(parents=True)
    (package/"setup").mkdir()
    shutil.copyfile(TOOL, package/"setup"/"linux.py")
    manager = package/"bin"/"rove-manage"
    manager.write_text("""#!/usr/bin/python3 -I
import json, pathlib, sys, time
if sys.argv[1:3] != ['verify', '--root'] or len(sys.argv) != 4:
    sys.exit(3)
root = pathlib.Path(sys.argv[3])
version = (root/'current').read_text()
if pathlib.Path(__file__).parent.name == 'desktop-v1' and (root/'pause').exists():
    (root/'paused').write_text('after manifest reservation')
    for tick in range(100):
        if not (root/'pause').exists():
            break
        time.sleep(0.05)
(root/'verified').write_text(version)
print(json.dumps({'ok': version != 'failure', 'current': version, 'previous': ''}))
""", encoding="utf-8")
    manager.chmod(0o700)
    root = base/"程序 $USER #1"
    for name in ("1.0.0-alpha.1", "1.0.0-alpha.2"):
        version = root/"versions"/name
        for leaf in ("brand/icon-256.png", "site/index.html", "bin/rove-runtime"):
            path = version/leaf
            path.parent.mkdir(parents=True)
            if leaf.startswith("bin/"):
                path.write_bytes(b"test placeholder, never executed")
            else:
                shutil.copyfile(ROOT/leaf, path)
    (root/"current").write_text("1.0.0-alpha.1")
    return root, manager, package/"setup"/"linux.py"


def gio_test(env, menu, root, version=None):
    """Explicit manual launch. No host display, browser, D-Bus or system associations."""
    gio = "/usr/bin/gio"
    if not os.access(gio, os.X_OK):
        return "unavailable"
    if version is None:
        proof = root/"verified"
        proof.unlink(missing_ok=True)
        run([gio, "launch", menu], env)
        wait_for(proof)
        check(proof.read_bytes() == (root/"current").read_bytes(), "desktop Exec reached pinned manager")
        version = (root/"current").read_text()
    # Create a throwaway fake HTML handler strictly inside this artificial desktop.
    home = Path(env["HOME"])
    handler = home/"receive.py"
    capture = home/"dispatch.json"
    capture.unlink(missing_ok=True)
    handler.write_text(
        "import json, os, pathlib, sys\n"
        "pathlib.Path(os.environ['HOME'], 'dispatch.json').write_text(json.dumps(sys.argv[1:]))\n")
    target = menu.parent/"local-test-handler.desktop"
    types = ("text/html", "application/octet-stream", "text/plain")
    def quoted(path):
        value = "".join("\\" + c if c in '"\\$`' else c for c in str(path))
        return '"' + value.replace("\\", "\\\\").replace("%", "%%") + '"'

    target.write_text("[Desktop Entry]\nType=Application\nName=Isolated test receiver\n"
                      f'Exec={quoted(sys.executable)} -I -B {quoted(handler)} %u\n'
                      "MimeType=" + ";".join(types) + ";\nTerminal=false\n")
    # Limit lookup to the fixture home. Do not call xdg-mime or alter real user defaults.
    mapping = "".join(f"{mime}={target.name};\n" for mime in types)
    (menu.parent/"mimeinfo.cache").write_text("[MIME Cache]\n" + mapping)
    prefs = Path(env["XDG_CONFIG_HOME"])/"mimeapps.list"
    prefs.parent.mkdir(exist_ok=True)
    prefs.write_text("[Default Applications]\n" + mapping)
    before = prefs.read_bytes()
    run([gio, "launch", menu], {**env, "WAYLAND_DISPLAY": "isolated-nonexistent-display"})
    wait_for(capture)
    page = root/"versions"/version/"site/index.html"
    check(json.loads(capture.read_text()) in ([str(page)], [page.as_uri()]),
          "exact offline file reached isolated receiver")
    check(prefs.read_bytes() == before, "default applications retained")
    return "menu → verified current version → isolated file receiver"


def interrupt(env, tool, root, menu, manifest):
    """Cancel our child during verification of the newly written manager copy."""
    pause = root/"pause"
    pause.write_text("hold")
    proc = subprocess.Popen([*PYTHON, tool, "enable", "--root", root, "--menu"],
                            cwd=env["HOME"], env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        wait_for(root/"paused")
        check(manifest.is_file() and not menu.exists(), "registration paused before publication")
        proc.send_signal(signal.SIGINT)
        out, err = proc.communicate(timeout=8)
        check(proc.returncode != 0 and not err and json.loads(out)["error"] == "cancelled",
              "controlled cancellation reported")
        check(not menu.exists() and not manifest.exists(), "registration reservation rolled back")
    finally:
        pause.unlink(missing_ok=True)
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=8)


def checks(base, env):
    root, manager, tool = fixture(base)
    data, config, state = (Path(env["XDG_" + k + "_HOME"]) for k in ("DATA", "CONFIG", "STATE"))
    app = data/"rove-runtime"/"desktop-v1"
    manifest = state/"rove-runtime"/"desktop-v1.json"
    menu = data/"applications"/ENTRY
    auto = config/"autostart"/ENTRY
    desktop = base/"桌面 existing"
    desktop.mkdir()
    shortcut = desktop/ENTRY
    add = ["enable", "--root", root]
    remove = ["disable", "--all"]
    invoke(env, "status")
    invoke(env, *add, ok=False, tool=tool)
    check(not any(p.exists() for p in (data, state, config)), "off by default")
    invoke({**env, "XDG_STATE_HOME": "../escape"}, *add, "--menu", ok=False, tool=tool)
    invoke({**env, "XDG_DATA_HOME": str(base/"bad\nExec=extra")}, *add, "--menu",
           ok=False, tool=tool)
    for reserved in ("versions", ".rove"):
        invoke({**env, "XDG_STATE_HOME": str(root/reserved/"state")}, *add, "--menu",
               ok=False, tool=tool)
        check(not (root/reserved/"state").exists(), "no state under the managed tree")
    invoke(env, *add, "--desktop", root/"versions", ok=False, tool=tool)
    check(not (root/"versions"/ENTRY).exists(), "no desktop writes in managed versions")
    invoke(env, *add, "--desktop", base/"absent", ok=False, tool=tool)
    check(not (base/"absent").exists(), "missing desktop is not invented")
    menu.parent.mkdir(parents=True, exist_ok=True)
    menu.write_text("another application")
    invoke(env, *add, "--menu", "--autostart", ok=False, tool=tool)
    check(not auto.exists() and not manifest.exists() and menu.read_text() == "another application",
          "preexisting menu never overwritten")
    menu.unlink()
    foreign = base/"marker"
    foreign.write_text("user-owned")
    menu.symlink_to(foreign)
    invoke(env, *add, "--menu", ok=False, tool=tool)
    check(menu.is_symlink() and foreign.read_text() == "user-owned", "leaf symlink refused")
    menu.unlink()
    link = base/"redirect"
    link.symlink_to(desktop, target_is_directory=True)
    invoke(env, *add, "--desktop", link, ok=False, tool=tool)
    check(not shortcut.exists(), "directory symlink refused")
    interrupt(env, tool, root, menu, manifest)
    defaults = {k: v for k, v in env.items() if k not in ("XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_STATE_HOME")}
    invoke(defaults, *add, "--menu", tool=tool)
    default_home = Path(env["HOME"])
    check((default_home/".local/share/applications"/ENTRY).is_file()
          and (default_home/".local/state/rove-runtime/desktop-v1.json").is_file()
          and not (default_home/".config/autostart"/ENTRY).exists(), "default XDG locations")
    invoke(defaults, *remove)
    bad = base/"writable"
    bad.mkdir()
    bad.chmod(0o777)
    invoke({**env, "XDG_DATA_HOME": str(bad)}, *add, "--menu", ok=False, tool=tool)
    check(not list(bad.iterdir()), "unsafe directory left alone")
    result = invoke(env, *add, "--menu", tool=tool)
    check(result["entries"] == ["menu"] and menu.is_file() and
          not auto.exists() and not shortcut.exists(), "menu only")
    check("MimeType=" not in menu.read_text() and "Exec=" in menu.read_text()
          and "Terminal=false" in menu.read_text(), "no file association")
    check(all((p.stat().st_mode & 0o077) == 0 for p in (manifest, menu, *app.iterdir())),
          "private registration")
    old = manifest.read_bytes()
    invoke(env, *add, "--menu")
    invoke(env, *add, "--menu", "--manager", manager)
    invoke(env, *add, "--menu", "--manager", TOOL, ok=False)
    check(manifest.read_bytes() == old, "repeat is idempotent and manager replacement refused")
    auto.parent.mkdir(parents=True, exist_ok=True)
    override = b"[Desktop Entry]\nType=Application\nHidden=true\n"
    auto.write_bytes(override)
    invoke(env, *add, "--autostart", ok=False)
    check(auto.read_bytes() == override and manifest.read_bytes() == old,
          "existing disabled login override preserved")
    auto.unlink()
    invoke({**env, "XDG_DATA_HOME": str(base/"other")}, *remove, ok=False)
    invoke(env, "open", ok=False)
    fd = os.open(manifest.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        invoke(env, *remove, ok=False)
    finally:
        os.close(fd)
    check(menu.is_file(), "lock conflict leaves menu")
    dispatch = gio_test(env, menu, root)
    manager.unlink()
    (root/"current").write_text("1.0.0-alpha.2")
    check(invoke(env, "status")["current"] == "1.0.0-alpha.2", "changed activation")
    (root/"current").write_text("../escape")
    invoke(env, "status", ok=False)
    (root/"current").write_text("failure")
    invoke(env, "status", ok=False)
    (root/"current").write_text("1.0.0-alpha.1")
    check(invoke(env, "status")["current"] == "1.0.0-alpha.1", "rollback selected")
    registered = invoke(env, *add, "--desktop", desktop, "--autostart")
    check(registered["entries"] == ["autostart", "desktop", "menu"]
          and os.access(shortcut, os.X_OK) and auto.is_file(), "independent opt-in")
    invoke(env, "disable", "--autostart")
    check(not auto.exists() and menu.exists() and shortcut.exists(), "autostart removed alone")
    invoke(env, *add, "--desktop", base, ok=False)
    invoke(env, *add, "--root", base, "--menu", ok=False)
    snapshot = manifest.read_bytes()
    meta = json.loads(snapshot)
    meta["schema"] = 999
    manifest.write_text(json.dumps(meta))
    invoke(env, *remove, ok=False)
    check(menu.exists() and shortcut.exists(), "future manifest left intact")
    meta = json.loads(snapshot)
    meta["files"]["../../foreign"] = hashlib.sha256(foreign.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(meta))
    invoke(env, *remove, ok=False)
    check(menu.exists() and foreign.read_text() == "user-owned", "unknown manifest paths denied")
    meta = json.loads(snapshot)
    meta["files"]["menu"] = hashlib.sha256(foreign.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(meta))
    invoke(env, *remove, ok=False)
    check(menu.exists(), "hash must match this registration")
    manifest.write_bytes(snapshot)
    hardlink = base/"shared"
    os.link(menu, hardlink)
    invoke(env, *remove, ok=False)
    check(menu.exists() and hardlink.exists(), "hardlinked file preserved")
    hardlink.unlink()
    manager_copy = app/"rove-manage"
    original = manager_copy.read_bytes()
    (root/"verified").unlink(missing_ok=True)
    manager_copy.write_bytes(original + b"\n")
    invoke(env, "status", ok=False)
    check(not (root/"verified").exists(), "changed manager never executed")
    manager_copy.write_bytes(original)
    menu.write_text("local edits")
    invoke(env, *remove, ok=False)
    check(menu.read_text() == "local edits" and shortcut.exists(), "changed entries preserved")
    menu.unlink()
    shortcut.unlink()
    shortcut.symlink_to(foreign)
    invoke(env, *remove, ok=False)
    check(shortcut.is_symlink() and foreign.read_text() == "user-owned", "replacement symlink retained")
    shortcut.unlink()
    personal = app/"keep.txt"
    personal.write_bytes(b"keep")
    project = root/"my recordings"
    project.mkdir()
    (project/"example.rvr").write_bytes(b"user")
    invoke(env, *remove)
    invoke(env, *remove)
    check(personal.read_bytes() == b"keep" and (project/"example.rvr").read_bytes() == b"user"
          and not manifest.exists() and not manager_copy.exists(), "data and unknown files retained")
    return dispatch


def real_manager(base, env, manager, sources):
    root = base/"安装 根"
    versions = []
    menu = Path(env["XDG_DATA_HOME"])/"applications"/ENTRY
    for source in sources:
        action = "update" if versions else "install"
        proc = run([manager, action, "--source", source, "--root", root], env)
        versions.append(json.loads(proc.stdout)["current"])
        if len(versions) == 1:
            invoke(env, "enable", "--root", root, "--manager", manager, "--menu")
        check(invoke(env, "status")["current"] == versions[-1], "native manager activation")
        gio_test(env, menu, root, versions[-1])
    if len(versions) > 1:
        run([manager, "rollback", "--root", root], env)
        check(invoke(env, "status")["current"] == versions[-2], "native rollback")
        gio_test(env, menu, root, versions[-2])
    current = invoke(env, "status")["current"]
    page = root/"versions"/current/"site/index.html"
    original = page.read_bytes()
    try:
        page.write_bytes(b"intentional integrity failure")
        invoke(env, "status", ok=False)
        invoke(env, "open", ok=False)
    finally:
        page.write_bytes(original)
    invoke(env, "status")
    invoke(env, "disable", "--all")
    run([manager, "uninstall", "--root", root], env)
    check(not menu.exists(), "normal removal")
    # If the program disappears first, the trusted external tool can still unregister it.
    run([manager, "install", "--source", sources[0], "--root", root], env)
    invoke(env, "enable", "--root", root, "--manager", manager, "--menu")
    run([manager, "uninstall", "--root", root], env)
    invoke(env, "status", ok=False)
    invoke(env, "disable", "--all")
    check(not menu.exists(), "late removal after uninstall")
    return versions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manager", type=Path)
    parser.add_argument("--package", action="append", default=[], type=Path)
    args = parser.parse_args()
    check(os.getuid() == os.geteuid() != 0 and sys.platform == "linux", "run unprivileged on Linux")
    check(SANDBOX.resolve() == SANDBOX, "redirected sandbox")
    SANDBOX.mkdir(parents=True, exist_ok=True, mode=0o700)
    check(SANDBOX.stat().st_uid == os.getuid() and not SANDBOX.stat().st_mode & 0o077,
          "private project-local sandbox required")
    check(bool(args.manager) == bool(args.package), "supply both manager and archive directory")
    if args.manager:
        for item in [args.manager, *args.package]:
            check(item.resolve(strict=True) == item.absolute() and item.resolve().is_relative_to(ROOT/"build"),
                  "only verified local build paths")
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir=SANDBOX) as folder:
        base = Path(folder)
        dispatch = checks(base, environment(base))
        versions = []
        if args.manager:
            native = base/"native"
            native.mkdir()
            versions = real_manager(native, environment(native), args.manager.resolve(),
                                    [item.resolve() for item in args.package])
    print(json.dumps({"linux_setup_checks": CHECKS, "gio": dispatch, "manager_versions": versions,
                      "real_desktop": False, "real_login": False}))


if __name__ == "__main__":
    main()
