#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exercise a hidden sandbox build or launch a production build on a private desktop.

The sandbox build redirects all three shell locations beneath build/windows-setup-*.
The release smoke probe only checks initial state, language and close. Neither test
registers file types, activates a desktop or launches a shortcut.
"""
from __future__ import annotations

import argparse
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import time
import zlib

if os.name != "nt":
    raise SystemExit("Windows desktop session required")

PROJECT = Path(__file__).resolve().parents[1]
MARKER = "RoveSetupSandbox/v1"
PATH, ACTION, BROWSE, STATUS, APPLY, CANCEL, LANGUAGE = range(101, 108)
DESKTOP, PROGRAMS, LOGIN, INFO, STATE = range(108, 113)
INSTALL, UPDATE, ROLLBACK, VERIFY, UNINSTALL, REMOVE = range(6)
WM_COMMAND, WM_SETTEXT, WM_GETTEXT, WM_CLOSE = 0x111, 12, 13, 16
CB_SETCURSEL, BM_GETCHECK, BM_SETCHECK, BM_CLICK = 0x14E, 0xF0, 0xF1, 0xF5
checks = 0


def check(condition, diagnostic):
    global checks
    checks += 1
    if not condition:
        raise AssertionError(diagnostic)


def until(fn, description, seconds=20):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        result = fn()
        if result:
            return result
        time.sleep(0.03)
    raise TimeoutError(description)


u = c.WinDLL("user32", use_last_error=True)
callback = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)


def function(lib, name, result, *types):
    call = getattr(lib, name)
    call.restype = result
    call.argtypes = types
    return call


enumerate_windows = function(u, "EnumWindows", w.BOOL, callback, w.LPARAM)
pid_of = function(u, "GetWindowThreadProcessId", w.DWORD, w.HWND, c.POINTER(w.DWORD))
property_of = function(u, "GetPropW", w.HANDLE, w.HWND, w.LPCWSTR)
child = function(u, "GetDlgItem", w.HWND, w.HWND, c.c_int)
enabled = function(u, "IsWindowEnabled", w.BOOL, w.HWND)
layered = function(u, "GetLayeredWindowAttributes", w.BOOL, w.HWND, c.POINTER(w.DWORD),
                   c.POINTER(w.BYTE), c.POINTER(w.DWORD))
get_rect = function(u, "GetWindowRect", w.BOOL, w.HWND, c.POINTER(w.RECT))
metric = function(u, "GetSystemMetrics", c.c_int, c.c_int)
send_with_timeout = function(u, "SendMessageTimeoutW", c.c_ssize_t, w.HWND, w.UINT,
                             w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t))
set_dpi = function(u, "SetProcessDpiAwarenessContext", w.BOOL, c.c_void_p)


def send(hwnd, msg, wp=0, lp=0):
    result = c.c_size_t()
    if not send_with_timeout(hwnd, msg, wp, lp, 2, 5000, c.byref(result)):
        raise RuntimeError("stalled setup control")
    return result.value


def capture(hwnd, out: Path):
    """Ask the hidden native window to print its own real client area into a DIB."""
    check(send(hwnd, 0x8000+8) == 1, "native capture")
    image = out.with_suffix(".raw").read_bytes()
    encode_image(image, out)


def encode_image(image, out):
    width, height = struct.unpack_from("<II", image)
    check(320 <= width <= 4096 and 240 <= height <= 4096, "unexpected window size")
    pixels = image[8:]
    check(len(pixels) == width*height*4, "capture length")
    rgb = bytearray(width * height * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = pixels[2::4], pixels[1::4], pixels[0::4]
    check(rgb.count(bytes.fromhex("10151b")) > 500 and rgb.count(bytes.fromhex("88da77")) > 100,
          "capture was blank")
    rows = b"".join(b"\0" + rgb[i:i+width*3] for i in range(0, len(rgb), width*3))

    def chunk(name, data):
        return (struct.pack(">I", len(data)) + name + data +
                struct.pack(">I", zlib.crc32(name+data)))

    with out.open("xb") as image:
        image.write(b"\x89PNG\r\n\x1a\n")
        image.write(chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)))
        image.write(chunk(b"IDAT", zlib.compress(rows, 9)))
        image.write(chunk(b"IEND", b""))


class Window:
    def __init__(self, package: Path):
        exe = package / "RoveSetup.exe"
        check(MARKER.encode("utf-16le") in exe.read_bytes(), "refusing production setup")
        self.proc = subprocess.Popen([str(exe)], cwd=package, close_fds=True,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            self.hwnd = until(self.find, "hidden test window")
            alpha, flags, rect = w.BYTE(), w.DWORD(), w.RECT()
            check(layered(self.hwnd, None, c.byref(alpha), c.byref(flags))
                  and flags.value & 2 and alpha.value == 0, "nontransparent test window")
            check(get_rect(self.hwnd, c.byref(rect)) and rect.right < metric(76)
                  and rect.bottom < metric(77), "window not offscreen")
        except BaseException:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait()
            raise

    def find(self):
        if self.proc.poll() is not None:
            raise RuntimeError(f"setup exited before showing controls ({self.proc.returncode})")
        matches = []

        @callback
        def visit(h, _):
            pid = w.DWORD()
            pid_of(h, c.byref(pid))
            if pid.value == self.proc.pid and property_of(h, MARKER) and child(h, APPLY):
                matches.append(h)
            return True

        enumerate_windows(visit, 0)
        return matches[0] if matches else None

    def control(self, ident):
        h = child(self.hwnd, ident)
        if not h:
            raise RuntimeError(f"control {ident} missing")
        return h

    def text(self, ident):
        buffer = c.create_unicode_buffer(2048)
        send(self.control(ident), WM_GETTEXT, len(buffer), c.addressof(buffer))
        return buffer.value

    def path(self, where):
        buffer = c.create_unicode_buffer(str(where))
        send(self.control(PATH), WM_SETTEXT, 0, c.addressof(buffer))
        check(self.text(PATH) == str(where), "destination did not round-trip")

    def choose(self, index):
        box = self.control(ACTION)
        check(send(box, CB_SETCURSEL, index) == index, "action")
        send(self.hwnd, WM_COMMAND, ACTION | (1 << 16), box)

    def click(self, ident):
        button = self.control(ident)
        check(enabled(button), f"disabled control {ident}")
        send(button, BM_CLICK)

    def checked(self, ident):
        return send(self.control(ident), BM_GETCHECK)

    def expect(self, status):
        actual = self.text(STATE)
        check(status in actual, (status, actual, self.text(INFO)))

    def wait(self, status):
        until(lambda: enabled(self.control(APPLY)), "manager completion", 60)
        self.expect(status)

    def apply(self, action, status="Complete"):
        self.choose(action)
        self.click(APPLY)
        if action != VERIFY:
            self.expect("Confirm this action")
            self.click(APPLY)
        self.wait(status)

    def close(self):
        if self.proc.poll() is None:
            send(self.hwnd, WM_CLOSE)
            self.proc.wait(timeout=15)
        check(self.proc.returncode == 0, "setup close")


def controls(ui, box):
    initial = Path(ui.text(PATH))
    check(initial.parent == box and not initial.exists(), "default path not isolated")
    check(not enabled(ui.control(BROWSE)), "test build must not show a folder picker")
    check(all(ui.checked(i) == 0 for i in (DESKTOP, PROGRAMS, LOGIN)), "unexpected opt-in")
    ui.path("")
    ui.click(APPLY)
    ui.expect("valid local folder")
    ui.path("relative")
    ui.click(APPLY)
    ui.expect("valid local folder")
    ui.path("")
    ui.choose(INSTALL)
    ui.expect("Ready")
    capture(ui.hwnd, box / "setup-en.png")
    ui.click(LANGUAGE)
    ui.expect("已准备好")
    capture(ui.hwnd, box / "setup-zh.png")
    ui.click(LANGUAGE)
    ui.path(initial)
    ui.click(APPLY)
    ui.expect("Confirm this action")
    check(not enabled(ui.control(PATH)), "editable after review")
    ui.click(CANCEL)
    ui.expect("Cancelled")
    check(not initial.exists(), "cancellation created a directory")
    ui.choose(UNINSTALL)
    check(not enabled(ui.control(LOGIN)), "startup available on uninstall")
    ui.click(APPLY)
    ui.click(CANCEL)
    ui.expect("Cancelled")
    check(not initial.exists(), "uninstall cancellation")
    ui.choose(INSTALL)
    return initial


def fixture(box, opts):
    package = box / "Offline package 安装"
    package.mkdir()
    shutil.copyfile(opts.setup, package / "RoveSetup.exe")
    shell = box / "shell"
    for name in ("desktop", "programs", "startup"):
        (shell / name).mkdir(parents=True)
    if not opts.controls_only:
        runtime = opts.runtime.resolve(strict=True)
        version = subprocess.check_output([str(runtime), "version"], timeout=15).strip()
        check(version == b"0.1.0-alpha.6", "alpha.6 runtime required")
        (package / "bin").mkdir()
        for name in ("rove-notify.exe", "rove-worker.exe", "rove-delivery.exe"):
            client = runtime.with_name(name)
            check(not client.is_symlink() and client.resolve(strict=True).parent == runtime.parent,
                  name+" build directory")
            shutil.copyfile(client, package / "bin" / name)
        for source, target in ((opts.manager, "rove-manage.exe"), (runtime, "rove-runtime.exe")):
            shutil.copyfile(source, package / "bin" / target)
        for name in ("LICENSE", "NOTICE", "README.md", "tools/verify.py", "site/index.html",
                     "site/app.js", "site/style.css", "site/results.js", "site/sample.js",
                     "brand/icon-32.png", "brand/mark-dark.svg", "brand/flow.svg",
                     "brand/architecture.svg", "docs/COMPATIBILITY.md", "docs/RESULTS.md"):
            (package / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(PROJECT / name, package / name)
        # Minimal installer exercise only. Never publish this hidden binary or fixture.
        (package / "VERSION").write_bytes(version + b"\n")
        rows = []
        for entry in sorted(package.rglob("*"), key=lambda p: p.relative_to(package).as_posix()):
            if entry.is_file():
                rows.append(hashlib.sha256(entry.read_bytes()).hexdigest() + "  " +
                            entry.relative_to(package).as_posix() + "\n")
        (package / "SHA256SUMS").write_bytes("".join(rows).encode("ascii"))
    return package


def integrations(ui, box, root, package, opts):
    links = [box / "shell" / name / "Rove Runtime.lnk" for name in ("desktop", "programs", "startup")]
    ui.click(STATUS)
    ui.wait("Complete")
    check("No active" in ui.text(INFO), "nonempty initial state")
    ui.apply(INSTALL)
    check("0.1.0-alpha.6" in ui.text(INFO), "installer version")
    installed = root / "versions" / "0.1.0-alpha.6" / "bin" / "rove-runtime.exe"
    check(subprocess.check_output([str(installed),"version"], timeout=15).strip()
          == b"0.1.0-alpha.6", "installed runtime version")
    notify = installed.with_name("rove-notify.exe")
    check(subprocess.check_output([str(notify), "--version"], timeout=15).splitlines()[:1]
          == [b"0.1.0-alpha.6"], "installed notify version")
    for name in ("rove-worker.exe", "rove-delivery.exe"):
        info = subprocess.check_output([installed.with_name(name), "--version"], timeout=15).splitlines()
        check(info == [b"0.1.0-alpha.6", b"TechABJ <zeruik@qq.com>"], "installed "+name)
    run = subprocess.check_output([str(installed),"demo","--count","3","--json"], timeout=15)
    check(json.loads(run.splitlines()[-1])["delivered"] == 3, "installed runtime smoke")
    check(all(not path.exists() for path in links), "implicit shortcut")
    check(not (root / ".rove-windows").exists(), "implicit shell metadata")
    ui.apply(VERIFY)
    ui.apply(ROLLBACK, "Unable to finish")
    ui.apply(UPDATE, "Unable to finish")
    ui.apply(UNINSTALL)

    occupied = box / "existing"
    occupied.mkdir()
    personal = occupied / "my notes.txt"
    personal.write_bytes(b"existing")
    ui.path(occupied)
    ui.apply(INSTALL, "Unable to finish")
    check(personal.read_bytes() == b"existing", "overwrote personal file")

    opted = box / "Three integrations 集成"
    ui.path(str(opted) + "\\")
    ui.choose(INSTALL)
    for ident in (DESKTOP, PROGRAMS, LOGIN):
        ui.click(ident)
        check(ui.checked(ident) == 1, "explicit shortcut")
    ui.apply(INSTALL)
    check(all(ui.checked(i) == 0 for i in (DESKTOP, PROGRAMS, LOGIN)), "options persisted")
    check(all(path.read_bytes().startswith(b"L\0\0\0") for path in links), "shell link header")
    check(len(list((opted / ".rove-windows").glob("*.owner"))) == 3, "ownership")
    ui.apply(REMOVE)
    check(all(not path.exists() for path in links), "link removal")
    ui.apply(VERIFY)
    ui.apply(UNINSTALL)

    root = box / "Conflicts and edits"
    ui.path(root)
    links[0].write_bytes(b"previous owner")
    ui.choose(INSTALL)
    for ident in (DESKTOP, PROGRAMS, LOGIN):
        ui.click(ident)
    ui.apply(INSTALL, "Check shortcuts")
    check(links[0].read_bytes() == b"previous owner", "overwrote existing shortcut")
    links[1].write_bytes(b"user modification")
    personal = root / "keep.rvr"
    personal.write_bytes(b"recording")
    ui.apply(UNINSTALL, "Check shortcuts")
    check(personal.read_bytes() == b"recording", "removed recording")
    check(links[0].read_bytes() == b"previous owner" and links[1].read_bytes() == b"user modification"
          and not links[2].exists(), "ownership checks")

    if opts.previous:
        target = box / "Previous 旧版"
        old = subprocess.run([str(package / "bin" / "rove-manage.exe"), "install",
                              "--source", str(opts.previous.resolve(strict=True)), "--root", str(target)],
                             capture_output=True, timeout=60, check=True)
        previous = json.loads(old.stdout)["current"]
        check(previous in {f"0.1.0-alpha.{i}" for i in range(1, 6)}, "previous version")
        ui.path(target)
        ui.choose(UPDATE)
        ui.click(LOGIN)
        ui.apply(UPDATE)
        latest = links[2].read_bytes()
        check("Active 0.1.0-alpha.6" in ui.text(INFO), "update")
        ui.apply(ROLLBACK)
        check("Active " + previous in ui.text(INFO), "rollback")
        check(links[2].read_bytes() != latest, "shortcut not retargeted")
        ui.apply(VERIFY)
        ui.apply(UNINSTALL)
        check(not links[2].exists(), "stale startup shortcut")

    damaged = box / "Corrupt"
    ui.path(damaged)
    (package / "site/index.html").write_bytes(b"modified fixture")
    ui.apply(INSTALL, "Unable to finish")
    check("content_mismatch" in ui.text(STATE), "did not show integrity error")
    check(not (damaged / "versions").exists(), "corrupt fixture was activated")



def production_smoke(exe: Path, box: Path):
    """Open only this trusted build on a private, never-activated desktop."""
    import uuid
    kernel = c.WinDLL("kernel32", use_last_error=True)
    create_desktop = function(u, "CreateDesktopW", w.HANDLE, w.LPCWSTR, w.LPCWSTR, c.c_void_p,
                              w.DWORD, w.DWORD, c.c_void_p)
    close_desktop = function(u, "CloseDesktop", w.BOOL, w.HANDLE)
    thread_desktop = function(u, "GetThreadDesktop", w.HANDLE, w.DWORD)
    select_desktop = function(u, "SetThreadDesktop", w.BOOL, w.HANDLE)
    thread_id = function(kernel, "GetCurrentThreadId", w.DWORD)
    close_handle = function(kernel, "CloseHandle", w.BOOL, w.HANDLE)
    wait_process = function(kernel, "WaitForSingleObject", w.DWORD, w.HANDLE, w.DWORD)
    exit_code = function(kernel, "GetExitCodeProcess", w.BOOL, w.HANDLE, c.POINTER(w.DWORD))
    position = function(u, "SetWindowPos", w.BOOL, w.HWND, w.HWND, c.c_int, c.c_int,
                        c.c_int, c.c_int, w.UINT)
    class_name = function(u, "GetClassNameW", c.c_int, w.HWND, w.LPWSTR, c.c_int)
    print_window = function(u, "PrintWindow", w.BOOL, w.HWND, w.HDC, w.UINT)
    g = c.WinDLL("gdi32", use_last_error=True)
    get_client = function(u, "GetClientRect", w.BOOL, w.HWND, c.POINTER(w.RECT))
    mem_dc = function(g, "CreateCompatibleDC", w.HDC, w.HDC)
    delete_dc = function(g, "DeleteDC", w.BOOL, w.HDC)
    create_bitmap = function(g, "CreateDIBSection", w.HBITMAP, w.HDC, c.c_void_p, w.UINT,
                             c.POINTER(c.c_void_p), w.HANDLE, w.DWORD)
    select_object = function(g, "SelectObject", w.HGDIOBJ, w.HDC, w.HGDIOBJ)
    delete_object = function(g, "DeleteObject", w.BOOL, w.HGDIOBJ)
    flush = function(g, "GdiFlush", w.BOOL)

    class Startup(c.Structure):
        _fields_ = [("cb", w.DWORD), ("reserved", w.LPWSTR), ("desktop", w.LPWSTR),
                    ("title", w.LPWSTR), ("coords", w.DWORD * 7), ("flags", w.DWORD),
                    ("show", w.WORD), ("count", w.WORD), ("data", c.c_void_p),
                    ("handles", w.HANDLE * 3)]

    class Process(c.Structure):
        _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE),
                    ("pid", w.DWORD), ("tid", w.DWORD)]

    spawn = function(kernel, "CreateProcessW", w.BOOL, w.LPCWSTR, w.LPWSTR, c.c_void_p, c.c_void_p,
                     w.BOOL, w.DWORD, c.c_void_p, w.LPCWSTR, c.POINTER(Startup), c.POINTER(Process))

    def shot(ui, language):
        check(not ui.text(PATH), "privacy guard")
        rect = w.RECT()
        check(get_client(ui.hwnd, c.byref(rect)), "native surface")
        width, height = rect.right, rect.bottom
        check(320 <= width <= 4096 and 240 <= height <= 4096, "surface size")
        header = c.create_string_buffer(struct.pack("<IiiHHIIiiII",40,width,-height,1,32,0,0,0,0,0,0))
        dc = mem_dc(None)
        pixels = c.c_void_p()
        bmp = create_bitmap(dc,header,0,c.byref(pixels),None,0)
        check(dc and bmp and pixels.value,"capture resources")
        original = select_object(dc,bmp)
        try:
            check(print_window(ui.hwnd,dc,1), "PrintWindow")
            flush()
            raw = c.string_at(pixels,width*height*4)
        finally:
            select_object(dc,original)
            delete_object(bmp)
            delete_dc(dc)
        check(not ui.text(PATH), "destination not cleared")
        image = struct.pack("<II",width,height) + raw
        encode_image(image,box / f"release-{language}.png")

    def find():
        matches = []

        @callback
        def visit(h, _):
            pid = w.DWORD()
            pid_of(h, c.byref(pid))
            if pid.value == proc.pid:
                cls = c.create_unicode_buffer(128)
                class_name(h,cls,len(cls))
                if cls.value == "RoveRuntimeSetup" and child(h, APPLY):
                    matches.append(h)
            return True
        enumerate_windows(visit,0)
        return matches[0] if matches else None

    exe = exe.resolve(strict=True)
    check(MARKER.encode("utf-16le") not in exe.read_bytes(), "release binary required")
    deskname = "RoveProbe" + uuid.uuid4().hex
    old = thread_desktop(thread_id())
    # READOBJECTS, CREATEWINDOW, CREATEMENU, ENUMERATE, WRITEOBJECTS. No switch permission.
    private = create_desktop(deskname,None,None,0,0xC7,None)
    if not private:
        raise c.WinError(c.get_last_error())
    proc = Process()
    ui = object.__new__(Window)
    ui.hwnd = None
    try:
        if not select_desktop(private):
            raise c.WinError(c.get_last_error())
        info = Startup()
        info.cb, info.desktop, info.flags, info.show = c.sizeof(info), deskname, 1, 0
        args = c.create_unicode_buffer(subprocess.list2cmdline([str(exe)]))
        if not spawn(str(exe),args,None,None,False,0,None,str(exe.parent),
                     c.byref(info),c.byref(proc)):
            raise c.WinError(c.get_last_error())
        ui.hwnd = until(find,"isolated production window")
        # Do not run the manager, Browse, shell integration, or any install command.
        check(not property_of(ui.hwnd, MARKER), "test marker in production build")
        check(enabled(ui.control(BROWSE)), "production Browse should be available")
        check(all(ui.checked(i)==0 for i in (DESKTOP,PROGRAMS,LOGIN)), "unexpected opt-in")
        check(bool(ui.text(PATH)), "missing per-user default")
        ui.path("")
        check(position(ui.hwnd,None,metric(76)-5000,metric(77)-5000,0,0,0x55), "offscreen position")
        bounds=w.RECT()
        check(get_rect(ui.hwnd,c.byref(bounds)) and bounds.right < metric(76) and bounds.bottom < metric(77),
              "not offscreen")
        if ui.text(APPLY)!="Install":
            ui.click(LANGUAGE)
        ui.expect("Ready")
        shot(ui,"en")
        ui.click(LANGUAGE)
        ui.expect("已准备好")
        shot(ui,"zh")
        check(all(ui.checked(i)==0 for i in (DESKTOP,PROGRAMS,LOGIN)), "language changed options")
    finally:
        if ui.hwnd:
            send(ui.hwnd,WM_CLOSE)
        if proc.process:
            finished=wait_process(proc.process,10000)
            code=w.DWORD()
            exit_code(proc.process,c.byref(code))
            close_handle(proc.thread)
            close_handle(proc.process)
        select_desktop(old)
        close_desktop(private)
    check(finished==0 and code.value==0, "production close")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--setup", required=True, type=Path)
    p.add_argument("--controls-only", action="store_true")
    p.add_argument("--production-smoke", action="store_true",
                   help="isolated release launch only, no install or shell changes")
    p.add_argument("--manager", type=Path)
    p.add_argument("--runtime", type=Path)
    p.add_argument("--previous", type=Path, help="optional verified extracted Windows alpha.1 to alpha.5")
    opts = p.parse_args()
    if not opts.production_smoke and not opts.controls_only and (not opts.manager or not opts.runtime):
        p.error("provide --manager and --runtime or choose --controls-only")
    set_dpi(c.c_void_p(-4))
    build = PROJECT / "build"
    build.mkdir(exist_ok=True)
    check(build.resolve() == build.absolute(), "redirected test directory")
    box = Path(tempfile.mkdtemp(prefix="windows-setup-", dir=build))
    if opts.production_smoke:
        production_smoke(opts.setup, box)
        print(json.dumps({"suite": "windows_setup", "scope":"production_smoke","checks":checks,
                          "screenshots":box.relative_to(PROJECT).as_posix()}))
        return
    package = fixture(box, opts)
    ui = Window(package)
    try:
        root = controls(ui, box)
        if opts.controls_only:
            ui.click(STATUS)
            ui.wait("Unable to finish")
        else:
            integrations(ui, box, root, package, opts)
    finally:
        ui.close()
    print(json.dumps({"suite": "windows_setup", "checks": checks,
                      "scope": "controls" if opts.controls_only else "sandbox",
                      "previous_version": bool(opts.previous), "real_shell_changes": False,
                      "screenshots": str(box.relative_to(PROJECT).as_posix())}))


if __name__ == "__main__":
    main()
