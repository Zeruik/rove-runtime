# SPDX-License-Identifier: MIT
"""Independent Preview 2 and CSV reads on a temporary unpacked kit."""
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
PY=[sys.executable,"-I","-B","-S"]
CLI=PY+[str(ROOT/"tools/room_csv.py")]


def call(data,op,pin,profile="room-csv/1",error=None):
    p=subprocess.run(CLI+[profile,op,pin],input=data,capture_output=True,timeout=15)
    if error:
        assert p.returncode==2 and not p.stdout and json.loads(p.stderr)==dict(error=error,retry=False),p.stderr
    else:
        assert p.returncode==0 and not p.stderr,p.stderr
        return p.stdout


def preview_checks(raw,data,pin,manifest):
    assert manifest["preview"]=="room-preview/1" and manifest["builtin"]
    assert manifest["unknownOnly"]==["subscriber_visible_ns","processing"]
    assert "session" in manifest["unavailable"] and "unit" in manifest["known"]

    def inspect(source,op="restore",needs=(),profile="room-csv/1",ok=False):
        args=[profile,op,pin,*needs]
        p=subprocess.run(CLI+["preview",*args],input=source,capture_output=True,timeout=15)
        report=json.loads(p.stdout)
        assert p.returncode==(0 if ok else 2) and not p.stderr
        assert report["eligible"] is ok and report["retry"] is False
        assert report["selected"]==("room-csv/1" if ok else None)
        if not ok:
            assert "firstRecorded" not in report and "outputSha256" not in report
            refusal=subprocess.run(CLI+args,input=source,capture_output=True,timeout=15)
            assert refusal.returncode==2 and not refusal.stdout
            assert json.loads(refusal.stderr)["error"]==report["error"]
        return report

    for source,target,op in ((raw,data,"export"),(data,raw,"restore")):
        report=inspect(source,op,("clock","value","unit","recorded_visible_ns"),ok=True)
        assert report["outputSha256"]==sha256(target).hexdigest()
        assert report["outputBytes"]==len(target) and report["inputBytes"]==len(source)
        assert report["counts"]==dict(temperature=6,relative_humidity=len(raw.splitlines())-8)
        assert report["firstRecorded"]["recorded_visible_ns"]==int(raw.splitlines()[1].split()[5])
    if len(raw.splitlines())!=11:
        return
    cases=[]
    for old,new,field in [(b",sim_ns,",b",,","missing_clock_2"),
                          (b",sim_ns,",b",utc,","unsupported_clock_2"),
                          (b",mC,",b",,","missing_unit_2"),
                          (b",mC,",b",degC,","unsupported_unit_2"),
                          (b",unknown,unknown",b",0,unknown","cannot_preserve_subscriber_visible_ns_2"),
                          (b",unknown,unknown",b",unknown,ok","cannot_preserve_processing_2"),
                          (b",capture_ns,",b",utc_ns,","missing_capture_ns"),
                          (b",unit,",b",unit,session,","unavailable_session"),
                          (b",clock,",b",clock,clock,","duplicate_column"),
                          (b",lab,",b",,","missing_source_2")]:
        result=inspect(data.replace(old,new,1))
        assert field in result["fields"],result
        cases.append(field)
    for need,error in [("session","unavailable_session"),("processing","unknown_only_processing"),
                       ("subscriber_visible_ns","unknown_only_subscriber_visible_ns"),
                       ("anything","unsupported_field")]:
        assert inspect(data,needs=[need])["error"]==error
        cases.append(error)
    assert inspect(data,profile="room-csv/2")["error"]=="unsupported_profile"
    cases.append("unsupported_profile")
    print("RoomPreview",json.dumps(dict(platform=sys.platform,refusals=cases,
          previousArchive=pin,verifiedDirections=2,retry=False)),flush=True)


def verify(old,record):
    raw=record.read_bytes()
    pin=sha256(raw).hexdigest()
    manifest=json.loads(subprocess.check_output(CLI+["describe"],timeout=15))
    data=call(raw,"export",pin)
    assert data.count(b"\r\n")==len(raw.splitlines())-1
    reader=csv.DictReader(io.StringIO(data.decode("ascii"),newline=""),strict=True)
    assert reader.fieldnames==manifest["columns"]
    rows=list(reader)
    rebuilt=call(data,"restore",pin)
    preview_checks(raw,data,pin,manifest)
    assert rebuilt==raw==record.read_bytes()
    code="""import sys,json
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from rove_observation import rove_node
print(json.dumps(list(rove_node.history(sys.stdin.buffer))))
"""
    prior=json.loads(subprocess.check_output(PY+["-c",code],input=rebuilt,cwd=old,timeout=15))
    assert len(rows)==len(prior) and len(rows) in (9,12)
    for r,m in zip(rows,prior):
        kind,unit={1:("temperature","mC"),2:("relative_humidity","m%RH")}[m["kind"]]
        assert (r["kind"],r["unit"])==(kind,unit)
        assert r["source"]==m["source"]=="lab" and r["clock"]=="sim_ns"
        assert r["subscriber_visible_ns"]==r["processing"]=="unknown" and m["event"]=="history"
        assert r["archive_sha256"]==pin and r["profile"]=="room-csv/1"
        assert [int(r[k]) for k in ("sequence","capture_ns","recorded_visible_ns","value")]==[
            m[k] for k in ("seq","capture","visible","value")]
    print("RoomCSV",json.dumps(dict(platform=sys.platform,archive=pin,sourceBytes=len(raw),
          csvBytes=len(data),csvSha=sha256(data).hexdigest(),legacyRows=len(prior),
          temperature=sum(r["kind"]=="temperature" for r in rows),unchanged=True)),flush=True)
    if len(rows)==9:
        for a,b,reason in [(b"room-csv/1",b"room-csv/2","profile_2"),
                           (b",lab,",b",other,","source_2"),(b",sim_ns,",b",utc,","clock_2"),
                           (b",temperature,",b",batch,","kind_2"),(b",mC,",b",C,","unit_2"),
                           (b",unknown,",b",0,","receipt_2"),(b",mC,1,",b",mC,1.0,","integer_2"),
                           (b",mC,1,",b",mC,2,","gap, duplicate or old capture"),
                           (b"\r\n",b"\n","noncanonical_csv"),(b"profile,",b"extra,","columns")]:
            assert a in data
            call(data.replace(a,b,1),"restore",pin,error=reason)
        call(data,"restore","0"*64,error="origin_2")
        call(data,"restore",pin,"room-csv/2",error="unsupported_profile")
        call(data,"live",pin,error="unsupported_operation")
        call(data.splitlines(True)[0]+b"".join(data.splitlines(True)[1:-1]),"restore",pin,error="archive_mismatch")
        call(data[:-1],"restore",pin,error="noncanonical_csv")
        call(b"x"*16385,"restore",pin,error="input_limit")
        call(raw[:-1],"export",pin,error="archive_mismatch")
        print("RoomCSV refusals 17, no partial stdout",flush=True)
