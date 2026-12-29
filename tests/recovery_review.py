# SPDX-License-Identifier: MIT
"""Recount the committed N6 traces and check that false recovery is rejected."""
from pathlib import Path
import copy
import json
import runpy
import struct
import zlib

ROOT=Path(__file__).resolve().parents[1]
study=runpy.run_path(str(ROOT/"tests/recovery.py"))


def check(ok):
    if not ok:
        raise AssertionError("recovery cross-check")


def inspect(data):
    r=bytes.fromhex(data)
    check(len(r)==48 and int.from_bytes(r[44:],"little")==zlib.crc32(r[:44]))
    seq,capture,value=struct.unpack_from("<QQd",r,12)
    check(capture==100_000_000*seq)
    return seq,value


def verify(row):
    result=study["score"](row)
    total=976
    for name in ["fast","slow"]:
        slow=name=="slow"
        visible=set(range(1,20))-{5}
        if slow:
            visible-=set(range(13,17))
        total+=48*len(visible)
        last=0
        valid=0
        proof=False
        for tick,data in enumerate(row[name]["reads"],1):
            at,done,ref,c,note,items=data
            if not done:
                continue
            latest=max(i for i in visible if i<=tick)
            check(ref==(latest if at-latest*100_000_000<=350_000_000 else 0))
            if ref and done<=tick*100_000_000+20_000_000:
                truth=20+tick/8 if tick<=7 else 23
                valid+=int(abs(c-truth)<=.25 and (tick!=8 or ref==8))
            total+=8*len(note)+48*len(items)
            if note:
                check(note[1]==(2 if slow else 1))
                if tick>last+1:
                    check(note[5:7]==[last+1,tick-1])
            frames=dict(map(inspect,items))
            if slow and 7 in frames and 8 in frames:
                check(frames[7]==20.875 and frames[8]==23 and tick>8)
                proof=True
            last=tick
        check(valid==result[name]["valid"])
        if slow:
            check(proof==result[name]["recovery"]["proof"])
    check(total==result["total"])


def reject(row):
    try:
        study["score"](row)
    except ValueError:
        return
    raise AssertionError("mutated evidence accepted")


if __name__=="__main__":
    for os in ("win","wsl"):
        path=ROOT/"evidence"/("n6-"+os+".jsonl")
        rows=list(map(json.loads,path.read_text(encoding="ascii").splitlines()))
        for row in rows:
            verify(row)
        baseline=next(r for r in rows if r["policy"]=="C")
        for field,wrong in ((2,8),(4,[]),(5,[])):
            altered=copy.deepcopy(baseline)
            altered["slow"]["reads"][10][field]=wrong
            reject(altered)
        crossed=copy.deepcopy(baseline)
        crossed["slow"]["reads"][10][4][1]=1
        reject(crossed)
        corrupt=copy.deepcopy(baseline)
        corrupt["slow"]["reads"][10][5].reverse()
        reject(corrupt)
        print(os,"recounted",len(rows),"trials and rejected five mutations")
