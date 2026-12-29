# SPDX-License-Identifier: MIT
"""Use a trusted rove-notify executable with an empty output directory."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import time
import tempfile
import tracemalloc

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/"tools"), str(HERE)]
import notice as oracle
import rove_reader as sdk

MS = 1_000_000


def reject(fn, *args, **kw):
    try:
        fn(*args, **kw)
    except ValueError:
        return
    raise AssertionError("accepted invalid input")


def edit(data, i, **kw):
    at = i*72
    fields = list(oracle.BODY.unpack(data[at:at+68]))
    for name, value in kw.items():
        fields[dict(kind=2, flag=3, at=8, freshness=9, value=11)[name]] = value
    return data[:at]+oracle.seal(oracle.BODY.pack(*fields))+data[at+72:]


def profile(fn):
    # Only the Python consumption step. Measure allocation in a separate call.
    start, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = fn()
    elapsed, used = time.perf_counter_ns()-start, time.process_time_ns()-cpu
    tracemalloc.start()
    assert fn() == result
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return dict(elapsed_ns=elapsed, cpu_ns=used, peak_python_B=peak)


def main(exe, out):
    out.mkdir()
    info = dict(platform=sys.platform, python=sys.version.split()[0],
                writer=hashlib.sha256(exe.read_bytes()).hexdigest())
    def capture(name, *options):
        data = oracle.run(exe,*options)
        (out/name).write_bytes(data)
        return data
    raw = capture("room.rvr","--record")
    assert raw == oracle.recording()
    samples = sdk.recording(raw)
    assert len(samples) == 20 and samples[-1].sequence == 20
    for bad in (b"",raw[:-1],raw+b"x",raw[:16]+raw[64:112]+raw[64:],
                raw[:-1]+bytes([raw[-1]^1]), oracle.seal(b"RVR2"+raw[4:12])+raw[16:],
                raw[:16]+oracle.seal(raw[16:44]+struct.pack("<d",float("nan"))+raw[52:60])+raw[64:]):
        reject(sdk.recording,bad)
    hold = capture("hold.rdn","--events")
    velocity = capture("velocity.rdn","--velocity","--events")
    copies = capture("room.rvf","--display")
    assert copies == capture("velocity.rvf","--velocity","--display") == oracle.display(oracle.REFRESH)
    assert hold == oracle.events(False,936) and velocity == oracle.events(True,936)
    low = ("--budget","144")
    denied = capture("decline.rdn",*low,"--events")
    assert denied == oracle.run(exe,*low,"--fallback","--events")
    assert oracle.run(exe,*low,"--display") == b""
    ordinary = capture("ordinary.rvf",*low,"--fallback","--display")
    assert tuple(m.sequence for m in sdk.ordinary(raw,ordinary)) == oracle.ORDINARY
    reject(sdk.ordinary,raw,ordinary+ordinary[:48])
    reject(sdk.replay,raw,denied,ordinary,generation=1)
    assert sdk.replay(raw,denied,b"",generation=1).at(108*MS) == ("cancelled",None,None)
    reject(sdk.replay,raw,velocity,copies,generation=1)
    reject(sdk.replay,raw,hold,copies,generation=2)
    reject(sdk.replay,raw,hold,copies,generation=1,budget=576)
    def join(data, values=copies):
        return sdk.replay(raw,data,values,generation=1,allow_hints=True)
    reject(join,velocity,copies[:-48])
    reject(join,velocity,raw[64:112]+copies[48:])
    negative = list(oracle.corruptions())
    for _, data in negative:
        reject(join,data)
    for data in (edit(velocity,0,freshness=95*MS),edit(velocity,2,at=199*MS),
                 edit(velocity,7,value=0.0),edit(velocity,11,flag=1)):
        reject(join,data)
    invalidated = edit(velocity,3,kind=5,at=300*MS)
    assert join(invalidated).at(300*MS)[2] is None
    expired = edit(velocity,11,flag=1,at=2100*MS)
    assert join(expired).at(2100*MS) == ("lease_expired",None,None)
    for data in (hold, velocity):
        r = join(data)
        assert r.at(108*MS-1)[1] is None
        assert r.at(650*MS)[1].sequence == 6
        assert r.at(808*MS)[1] == samples[7]
        assert r.at(1908*MS-1)[1].sequence == 16
        assert r.at(1908*MS) == ("cancelled",None,None)
    # Remove N3. A correction cannot refresh N1.
    no_refresh = join(velocity[:4*72]+velocity[5*72:],copies[:48]+copies[96:])
    assert no_refresh.at(450*MS)[1].sequence == 1
    assert no_refresh.at(450*MS+1) == ("stale",None,None)
    assert r.at(800*MS)[2].value == 21 and r.at(808*MS)[2] is None
    assert r.events[7].value == 2 and samples[7].celsius == 23
    late = edit(velocity,3,kind=5,at=346*MS)
    timeout = join(late[:4*72]+late[-72:],copies[:48])
    assert timeout.at(345*MS-1)[2] and timeout.at(345*MS)[2] is None
    cli = [sys.executable,"-I","-B",sdk.__file__,str(out/"room.rvr")]
    def run(*args, ok=True):
        p = subprocess.run(cli+list(args),capture_output=True,timeout=10)
        assert p.returncode == (0 if ok else 2)
        if ok:
            return json.loads(p.stdout)
        assert not p.stdout
    assert run()["count"] == 20
    flags = ("--events",str(out/"velocity.rdn"),"--display",str(out/"room.rvf"),
             "--generation","1","--at-ns",str(800*MS))
    run(*flags,ok=False)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        torn = Path(tmp)/"truncated.rdn"
        torn.write_bytes(velocity[:-1])
        run("--events",str(torn),"--display",str(out/"room.rvf"),
            "--generation","1","--allow-hints","--at-ns","108000000",ok=False)
    assert run(*flags,"--allow-hints")["hint"]["value"] == 21
    for name,control,display,fn in (
        ("archive",b"",b"",lambda: sdk.recording(raw)),
        ("ordinary",b"",ordinary,lambda: sdk.ordinary(raw,ordinary)),
        ("hold",hold,copies,lambda: sdk.replay(raw,hold,copies,generation=1)),
        ("velocity",velocity,copies,lambda: join(velocity)),
        ("decline",denied,b"",lambda: sdk.replay(raw,denied,b"",generation=1)),
        ("explicit_fallback",denied,ordinary,lambda: (
            sdk.replay(raw,denied,b"",generation=1),sdk.ordinary(raw,ordinary)))):
        info[name] = dict(total_B=len(raw)+len(control)+len(display), control_B=len(control),
                          copies=len(display)//48, **profile(fn))
    info["oracle_rejections"] = len(negative)
    info["archive_sha256"] = hashlib.sha256(raw).hexdigest()
    print(json.dumps(info,sort_keys=True))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("handoff.py path-to-rove-notify new-output-directory")
    main(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]))
