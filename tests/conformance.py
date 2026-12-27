#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Black-box oracle. Builds the bytes from the spec without importing Rove."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

VERSION = "0.1.0-alpha.1"
MAX = (1 << 64) - 2
STAMP = (1 << 63) - 1
FIXTURE = "d16a0fdda8a396a48eb2ae9e552be216035cd78f19037dfd234112c03780c314"
checks = 0
launches = 0


def check(condition, what):
    global checks
    checks += 1
    if not condition:
        raise AssertionError(what)


def seal(raw):
    return raw + zlib.crc32(raw).to_bytes(4,"little")


def packet(seq=1, t=0, c=20, variance=0.04, k=1, flags=0, major=1, minor=0,
           magic=b"ROVE", length=48):
    return seal(struct.pack("<4s4BIQQdd", magic, major, minor, k, flags, length,
                            seq, t, c, variance))


def header(count=1, width=48, magic=b"RVR1"):
    return seal(struct.pack("<4sII", magic, width, count))


def invoke(*args, data=None, code=0, timeout=10):
    global launches
    launches += 1
    p = subprocess.run([exe,*map(str, args)], input=data, capture_output=True,
                       timeout=timeout, check=False)
    check(p.returncode == code, (args[:2], p.returncode, p.stderr[:180]))
    return p


def events(result):
    return [json.loads(line) for line in result.stdout.splitlines()]


def check_cli(tmp):
    check(invoke("version").stdout.strip().decode() == VERSION, "version")
    check(b"TechABJ <zeruik@qq.com>" in invoke("about").stdout, "about")
    check(b"worker" in invoke("help").stdout, "help")
    for args in (["unknown"], ["replay"], ["demo","--count","-1"],
                 ["demo","--count","100001"], ["demo","--period-ms","0"],
                 ["demo","--depth","0"], ["demo","--depth","4097"],
                 ["demo","--count","1","--count","1"], ["demo","--policy","ignore"],
                 ["demo","--unknown","1"], ["bench","--count","18446744073709551616"],
                 ["worker","--mode","bad"], ["worker","--stamp","1"], ["worker","--resume","42"]):
        p = invoke(*args, data=b"", code=2)
        check(not p.stdout, "bad options wrote output")
    for mode, expected, dropped, rejected in (("latest",[2,5,6],3,0),("reject",[1,2,4],0,3)):
        result = events(invoke("graph","--json","--count",6,"--every",3,"--depth",2,
                               "--policy",mode,"--pace-ms",0))
        graph = [x for x in result if x["event"] == "graph"]
        check(len(graph) == 6 and all(0 <= x["queued"] <= 2 for x in graph), "graph depth")
        check(graph[-1]["last_delivery_ns"] >= 0, "latency counter")
        check([x["sequence"] for x in result if x["event"] == "sample"] == expected, "QoS order")
        check(result[-1]["dropped"] == dropped and result[-1]["rejected"] == rejected, "accounting")
    path = tmp / "room 传感器.rvr"
    cancel = events(invoke("demo","--count",6,"--every",5,"--cancel-at",3,"--json",
                           "--record",path,code=130))
    check(cancel[-1]["status"] == "cancelled" and cancel[-1]["dropped"] == 3
          and not path.exists(), "cancel published a file")
    first = invoke("demo","--count",6,"--record",path,"--json")
    raw = path.read_bytes()
    oracle = header(6) + b"".join(packet(i, i*100000000, 20+(i-1)/5) for i in range(1,7))
    check(raw == oracle and hashlib.sha256(raw).hexdigest() == FIXTURE, "fixture")
    invoke("demo","--count",3,"--record",path,code=2)
    check(path.read_bytes() == raw, "overwrote user capture")
    playback = invoke("replay","--input",path,"--json")
    check(events(first)[:-1] == events(playback)[:-1], "playback mismatch")
    check(events(playback)[-1]["delivered"] == 6, "playback count")
    # Fresh invocations accept the same path only for reading.
    return raw


def check_records(tmp, raw):
    path = tmp / "malformed.rvr"
    a = packet()
    bad = [b"", header(0), header(100001), header(0xffffffff), header(1,49)+a,
           header(magic=b"RVR2")+a, header(2)+a, header()+a+b"!",
           header()+packet(k=2), header()+packet(seq=2), header(2)+a+a,
           header(2)+packet(t=42)+packet(2,41), header()+packet(k=3,c=0,variance=0),
           raw[:-1]+bytes([raw[-1]^1]), raw[:15]+bytes([raw[15]^1])+raw[16:],
           raw[:20], raw[:100], raw[:-1]]
    for payload in bad:
        path.write_bytes(payload)
        check(not invoke("replay","--input",path,"--json",code=2).stdout,
              "invalid stream emitted data")
    # True upper bound. Consume only once at the very end to bound CLI output.
    with path.open("wb") as f:
        f.write(header(100000))
        for i in range(1,100001):
            f.write(packet(i, i))
    out = events(invoke("replay","--input",path,"--depth",1,"--every",100000,"--json",timeout=30))
    check(out[0]["sequence"] == 100000 and out[-1]["dropped"] == 99999, "max record")
    with path.open("ab") as f:
        f.write(b"!")
    check(not invoke("replay","--input",path,"--json",code=2).stdout, "oversize file")


def check_worker():
    a, b = packet(), packet(2)
    h = packet(13,0,0,0,3)
    ack = packet(k=2)
    p = invoke("worker",data=a+h+a+a+b)
    check(p.stdout == ack+packet(13,0,0,0,4)+ack*2+packet(2,k=2), "ACKs")
    report = json.loads(p.stderr)
    check(report["retries"] == 2 and report["delivered"] == 2 and report["last"] == 2, "dedup")
    p = invoke("worker","--resume",MAX-1,"--stamp",STAMP,
               data=packet(MAX,STAMP,10000,1e12))
    check(p.stdout == packet(MAX,STAMP,10000,1e12,2), "max packet")
    check(invoke("worker",data=packet(1,0,-273.15,0)).stdout == packet(1,0,-273.15,0,2), "min")
    for data in (a+packet(1,1), a+packet(3), a+b+a, a+packet(1,c=21),
                 packet(1,10)+packet(2,9), packet(c=-0.0)+packet(c=0.0)):
        p = invoke("worker",data=data,code=2)
        check(len(p.stdout) == (96 if data == a+b+a else 48), "invalid delivered")
    bad = [packet(magic=b"EVOR"),packet(major=2),packet(major=0),packet(minor=1),
           packet(k=2),packet(k=4,c=0,variance=0),packet(k=5),packet(k=255),packet(k=0),
           packet(0),packet(MAX+1),packet(t=STAMP+1),packet(t=2**64-1),packet(k=3),
           packet(k=3,c=-0.0,variance=0),packet(k=3,t=1,c=0,variance=0),
           packet(c=math.nextafter(-273.15,-math.inf)),packet(c=math.nextafter(10000,math.inf)),
           packet(variance=math.nextafter(0,-math.inf)),packet(variance=math.nextafter(1e12,math.inf))]
    bad += [packet(length=n) for n in (0,47,49,0xffffffff)]
    bad += [packet(flags=1<<i) for i in range(8)]
    for x in (math.nan,math.inf,-math.inf):
        bad.extend((packet(c=x),packet(variance=x)))
    bad += [a[:n] for n in (1,4,12,43,47)]
    bad += [a[:i]+bytes([a[i]^1])+a[i+1:] for i in (0,6,12,28,44,47)]
    for sample in bad:
        check(not invoke("worker",data=sample,code=2).stdout, "invalid worker response")
    check(not invoke("worker",data=b"").stdout, "EOF")
    # Deliberately vary producer write boundaries on one real pair of pipes.
    process = subprocess.Popen([exe,"worker"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE,bufsize=0)
    try:
        for n in range(1,48):
            chunk = packet(n,n)
            process.stdin.write(chunk[:n])
            process.stdin.write(chunk[n:])
        output, error = process.communicate(timeout=10)
        check(process.returncode == 0 and json.loads(error)["delivered"] == 47, "split frames")
        check(output == b"".join(packet(n,n,k=2) for n in range(1,48)), "fragmented ACK")
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()


def main():
    global exe
    p = argparse.ArgumentParser()
    p.add_argument("--exe", required=True, type=Path)
    exe = str(p.parse_args().exe.resolve(strict=True))
    with tempfile.TemporaryDirectory(dir=Path(exe).parent) as d:
        tmp = Path(d)
        raw = check_cli(tmp)
        check_records(tmp,raw)
        check_worker()
    print(json.dumps({"suite":"black_box","checks":checks,"invocations":launches,
                      "fixture_sha256":FIXTURE,"platform":sys.platform}))


if __name__ == "__main__":
    main()
