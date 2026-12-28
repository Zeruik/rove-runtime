# SPDX-License-Identifier: MIT
"""Storage interruption tests for the isolated notify test build only."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notice import LIMIT, ORDINARY, REFRESH, check, display, events, recording


def main(exe):
    expected = recording()
    results = {}
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        for name, status in (("short",0),("full",2),("sync",2),("close",2),
                             ("interrupt",71),("before",72),("after",73)):
            work = root/name
            work.mkdir()
            target = work/"room.rvr"
            cmd = [exe,"--save","--velocity","--events"]
            def run(fault):
                return subprocess.run(cmd, cwd=work, timeout=15, capture_output=True,
                                      env=dict(os.environ,ROVE_INJECT_SAVE=fault))
            p = run(name)
            check(p.returncode==status, (name,p.returncode,p.stderr))
            check(p.stdout==(events(True, LIMIT) if status==0 else b""),name)
            committed = name in ("short","after")
            check(target.exists()==committed,name)
            if committed:
                check(target.read_bytes()==expected,name)
            parts = sorted(x.stat().st_size for x in work.glob("*.part"))
            check(parts=={"interrupt":[61],"before":[976]}.get(name,[]),(name,parts))
            retry = run("")
            check(retry.returncode==(2 if committed else 0) and target.read_bytes()==expected,name)
            check(retry.stdout == (b"" if committed else events(True, LIMIT)), "retry stream")
            check(parts==sorted(x.stat().st_size for x in work.glob("*.part")),name)
            results[name] = dict(exit=status, published=committed, staging_bytes=parts,
                                 retry_exit=retry.returncode)
        # No partial display is observable when the independent save fails.
        for key, options, ids in (("refresh", [], REFRESH),
                                  ("unavailable", ["--budget", "144"], ()),
                                  ("fallback", ["--budget", "144", "--fallback"], ORDINARY)):
            folder = root / key
            folder.mkdir()
            emit = [exe, "--save", "--velocity", "--display", *options]
            def attempt(fault):
                return subprocess.run(emit, cwd=folder, timeout=15, capture_output=True,
                                      env=dict(os.environ, ROVE_INJECT_SAVE=fault))
            saved = folder / "room.rvr"
            bad = attempt("full")
            check(bad.returncode == 2 and not bad.stdout and not saved.exists(), key)
            good = attempt("")
            check(good.returncode == 0 and good.stdout == display(ids)
                  and saved.read_bytes() == expected, key)
            again = attempt("")
            check(again.returncode == 2 and not again.stdout and saved.read_bytes() == expected, key)
            results[key] = dict(display_bytes=len(good.stdout), retry_exit=good.returncode,
                                overwrite_exit=again.returncode)
        if sys.platform=="linux":
            import resource
            import signal
            def constrain():
                signal.signal(signal.SIGXFSZ,signal.SIG_IGN)
                resource.setrlimit(resource.RLIMIT_FSIZE,(128,128))
            with tempfile.TemporaryDirectory(dir=root) as folder:
                target=Path(folder)/"room.rvr"
                p=subprocess.run(cmd,cwd=folder,preexec_fn=constrain,capture_output=True,timeout=15)
                check(p.returncode==2 and not p.stdout and not target.exists(),"kernel limit")
                p=subprocess.run(cmd,cwd=folder,capture_output=True,timeout=15)
                check(p.returncode==0 and target.read_bytes()==expected,"limit retry")
        race = root/"parallel"
        race.mkdir()
        with subprocess.Popen(cmd,cwd=race,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as a:
            b=subprocess.run(cmd,cwd=race,timeout=15,capture_output=True)
            check(sorted([a.wait(timeout=15),b.returncode])==[0,2],"exclusive publishers")
        check((race/"room.rvr").read_bytes()==expected and not list(race.glob("*.part")),"race")
        print(json.dumps(dict(storage=results,one_publisher=True)))


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(strict=True))
