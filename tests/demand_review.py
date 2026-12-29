# SPDX-License-Identifier: MIT
"""Independent local byte accounting and fail-closed scorer checks."""
from pathlib import Path
import copy
import json
import runpy

root=Path(__file__).resolve().parents[1]
score=runpy.run_path(str(root/"tests/demand.py"))["score"]


def check(ok):
    if not ok:
        raise AssertionError("demand audit")


def recount(row):
    total=976
    for key,inputs in (("fast",18),("slow",14)):
        reader=row[key]
        total+=inputs*48
        for tick in reader["reads"]:
            total+=len(tick[4])*8+sum(len(bytes.fromhex(h)) for h in tick[5])
        for _,_,_,_,*frames in reader["fetches"]:
            total+=32+8+sum(len(bytes.fromhex(h)) for h in frames)
    check(total==score(row)["total"])


def mutations(row):
    for case in ("missing","duplicate","early","substitution","unsolicited"):
        x=copy.deepcopy(row)
        f=x["slow"]["fetches"]
        if case=="missing":
            f.clear()
        elif case=="duplicate":
            f.append(f[0])
        elif case=="early":
            f[0][1]=0
        elif case=="substitution":
            f[0][4]=f[0][5]
        else:
            x["fast"]["reads"][7][5]=f[0][4:]
        try:
            score(x)
        except ValueError:
            continue
        raise AssertionError(case)
    for code in (1,2,3):
        x=copy.deepcopy(row)
        x["slow"]["fetches"][0][3:]=[code]
        recount(x)
        t=score(x)
        check(t["total"]==score(row)["total"]-96 and t["slow"]["denied"]==1)
        check(not t["slow"]["recovered"] and not t["slow"]["recovery"]["proof"])
        check(t["slow"]["valid"]==score(row)["slow"]["valid"])


for os in ("win","wsl"):
    data=(root/"evidence"/("n7-"+os+".jsonl")).read_text(encoding="ascii")
    rows=list(map(json.loads,data.splitlines()))
    for row in rows:
        recount(row)
    mutations(next(r for r in rows if r["policy"]=="D"))
    print(os,len(rows),"trials, five invalid exchanges, three refusal codes")
