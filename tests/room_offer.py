# SPDX-License-Identifier: MIT
"""Independent, offline oracle for the Room preflight. Only --kits compiles anything."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT/"tools/room_trial.py"
FIXTURE = ROOT/"evidence/room-trial-native.jsonl"
BEFORE = "3a04971464abe9f6999e11dd7a8aeacc00143b8719995e747c23a81064947506"
ARCHIVE = "e2d57ed17848a77b152ff7ad4a56ebb5dd1caae2b22c14c4e7d082dd472d591a"
OLD, NEW = VERSIONS = ("1.0.0-preview.1", "1.0.0-preview.2")
FIELDS = ("room/1", "RPE1", "RN1", "RPJ1", "temperature/1 mC", "humidity/1 m%RH")
PAIRS = list(product(VERSIONS, repeat=2))


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def expected(writer, reader, alternatives):
    if (writer, reader) not in PAIRS:
        return False
    for row in alternatives:
        if type(row) in (list, tuple) and len(row) == 6 and all(
                type(row[i]) is str and row[i] == FIELDS[i] for i in range(6)):
            return True
    return False


def exercise(select, profiles, before):
    changed = [list(FIELDS) for _ in FIELDS]
    for i, row in enumerate(changed):
        row[i] = ("room/2","RPE2","RN9","RPJ2","temperature/1 C","humidity/1 %RH")[i]
    valid = list(FIELDS)
    cases = {"tuple": [FIELDS], "mixed": [changed[0],valid], "duplicate": [valid,valid],
             "no_offers": [], "bare_row": valid, "complementary": [changed[0],changed[1]],
             "short": [valid[:-1]], "extra": [valid+["extra"]], "reordered": [valid[::-1]],
             "non_string": [valid[:-1]+[True]], "wrong_case": [valid[:-1]+[valid[-1].lower()]],
             "nested": [[valid]], "missing_row": [None]}
    cases.update({f"field_{i}": [row] for i,row in enumerate(changed)})
    cases.update({f"record_{i}": [row] for i,row in enumerate(profiles)})
    mismatch = []
    accepted = 0
    total = 0
    for w,r in PAIRS + [("future", OLD), (NEW, "future")]:
        for name, offers in cases.items() if (w,r) in PAIRS else [("unknown_sdk",[FIELDS])]:
            target = expected(w,r,offers)
            try:
                chosen = select(w,r,offers)
            except ValueError as e:
                need(str(e) == "no reviewed common Room profile", "legacy error changed")
                actual = False
            else:
                need(type(chosen) is tuple and chosen == FIELDS, "noncanonical selection")
                actual = True
            if target != actual:
                mismatch.append([w[-1], r[-1], name, target, actual])
            total += 1
            accepted += actual
    known = [[w[-1],r[-1],name,True,False] for w,r in PAIRS
             for name in ("mixed","duplicate","record_0","record_1","record_2")]
    need(mismatch == (known if before else []), "unexpected decisions: "+str(mismatch))
    return dict(cases=total, accepted=accepted, rejected=total-accepted, mismatches=mismatch)


def call(args, raw=b"", code=0, timeout=10):
    p = subprocess.run([sys.executable,"-I","-B","-S",TOOL,*args],input=raw,cwd=ROOT,
                       capture_output=True,timeout=timeout)
    need(p.returncode == code and not p.stderr and len(p.stdout.splitlines()) == 1,
         "unexpected exit, stderr or response count")
    return json.loads(p.stdout)


def profile(args, raw, reason=None):
    d = call(["--check-profile",*args],raw,2 if reason else 0)
    target = dict(scope="offline_profile",current=False,transfer=False,unconfirmed="unknown",retry=False)
    if reason:
        target.update(status="stopped",reason=reason)
    else:
        target.update(status="match",profile=list(FIELDS))
    need(d == target and all(type(d[k]) is bool for k in ("retry","current","transfer")), "CLI contract")


def cli_checks(profiles):
    payloads = [json.dumps(p).encode() for p in profiles]
    for args in PAIRS:
        for data in payloads:
            profile(args,data)
    exact = payloads[0].ljust(1023,b" ")+b"\n"
    profile((OLD,NEW), exact)
    rejected = {}
    def stop(label,data,why,args=(OLD,NEW)):
        profile(args,data,why)
        rejected[label]=why
    stop("above_limit",exact+b" ","profile_too_large")
    stop("unknown_writer",payloads[0],"unknown_sdk",("future",NEW))
    stop("unknown_reader",payloads[0],"unknown_sdk",(OLD,"future"))
    stop("missing_reader",payloads[0],"invalid_arguments",(OLD,))
    stop("different_unit",payloads[0].replace(b" mC",b" C"),"no_common_profile")
    stop("wire_version",payloads[0].replace(b"RN1",b"RN9"),"no_common_profile")
    for label,raw in (("empty",b""),("broken",b"["),("encoding",b"\xff"),
                      ("object",b"{}"),("nested",b"["+payloads[0]+b"]"),
                      ("two_values",payloads[0]+payloads[1]),("short",b'["room/1"]'),
                      ("wrong_type",json.dumps([*FIELDS[:-1],False]).encode())):
        stop(label,raw,"invalid_profile")
    return dict(matched=4*len(payloads)+1, rejected=rejected)


def kits(directory, archived):
    sys.path.insert(0,str(ROOT/"tests"))
    from room_bash_trial import verify_zip
    files=[directory/f"rove-room-sdk-{v}.zip" for v in VERSIONS]
    hashes=[sha256(p.read_bytes()).hexdigest() for p in files]
    need(hashes == [k["sha256"] for k in archived[0]["runs"][:2]], "unreviewed assets")
    counts=[verify_zip(p,v) for p,v in zip(files,VERSIONS)]
    with ZipFile(files[0]) as old, ZipFile(files[1]) as new:
        for k in ("examples/room_cli.py","examples/room_ledger.py","rove_observation/rove_node.py"):
            need(old.read(k)==new.read(k), "client differs")
        need(all("tools/room_trial.py" not in z.namelist() for z in (old,new)), "unexpected checker")
    report=call(files,timeout=360)
    for existing in archived:
        for key in ("profile","runs","refused_profiles","damaged_copy","cleaned"):
            need(report[key]==existing[key], "kit regression: "+key)
    for pair in PAIRS:
        profile(pair,json.dumps(report["profile"]).encode())
    need(hashes==[sha256(p.read_bytes()).hexdigest() for p in files], "ZIP changed")
    return dict(sbom_files=counts, original_zips_unchanged=True, profile_rechecks=4, report=report)


def main(args):
    if args not in ([],["--before"]) and not (len(args)==2 and args[0]=="--kits"):
        sys.exit("no arguments, --before on the original checkout, or --kits ZIP_DIRECTORY")
    before = args==["--before"]
    source = sha256(TOOL.read_bytes()).hexdigest()
    need((source==BEFORE)==before and sha256(FIXTURE.read_bytes()).hexdigest()==ARCHIVE, "pins")
    reports = [v["record"] for v in map(json.loads,FIXTURE.read_bytes().splitlines()) if v["test"]=="RoomTrial"]
    profiles = [r["profile"] for r in reports]
    need(len(profiles)==3 and all(p==list(FIELDS) for p in profiles), "historical profiles")
    sys.path.insert(0,str(TOOL.parent))
    import room_trial
    need(Path(room_trial.__file__).resolve()==TOOL, "wrong checker")
    result = dict(tool_sha256=source, fixture_sha256=ARCHIVE, api=exercise(room_trial.negotiate,profiles,before))
    if not before:
        result["cli"]=cli_checks(profiles)
    if len(args)==2:
        result["kits"]=kits(Path(args[1]).resolve(),reports)
    print(json.dumps(result,separators=(",",":")))


if __name__ == "__main__":
    main(sys.argv[1:])
