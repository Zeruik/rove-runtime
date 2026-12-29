# SPDX-License-Identifier: MIT
"""Run from an extracted Rove SDK source kit."""
import argparse
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import subprocess
import sys

if __package__:
    from . import Snapshot, SCHEMA, recording
    from .rove_pull import fixture
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from rove_sdk import Snapshot, SCHEMA, recording
    from rove_sdk.rove_pull import fixture


MESSAGES = {
    "archive_digest":"Archive digest differs. Check the expected source before consuming. 档案摘要不符。",
    "source_archive_or_version":"Journal belongs to another source, recording or schema. 日志来源、档案或版本不符。",
    "generation":"Choose a higher generation after authorization. 请重新授权并提高代号。",
    "unknown_requires_explicit_retry":"Check the pending receipt before --retry-unknown. 请先核对未知回执。",
    "hint_grant":"Hints are disabled. Only opt in for a trusted history. 提示默认关闭。",
    "journal_size":"Incomplete journal. Preserve it for inspection. 日志不完整，请保留现场。",
    "journal_crc":"Journal integrity check failed. 日志校验失败。",
    "snapshot_mismatch":"The endpoint returned a different snapshot. 端点档案不符。",
    "crc":"Corrupt frame. Check the original files. 帧校验失败。",
    "session":"Already complete or active. Check status. 请检查消费进度。",
    "exists":"Destination exists. Resume or choose a new destination. 已存在，不覆盖。",
    "missing":"File or program missing. Check paths. 文件或程序不存在。",
    "io":"Local I/O or lock failure. Check status before retrying. 请检查读写权限和占用。",
    "endpoint":"Producer unavailable or incompatible. Check status. 生产端中断或不兼容。",
}


def emit(**values):
    print(json.dumps(dict(schema=SCHEMA,**values),allow_nan=False),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command",required=True)
    demo = sub.add_parser("demo",help="create a new synthetic recording directory")
    demo.add_argument("producer",type=Path)
    demo.add_argument("directory",type=Path)
    demo.add_argument("--policy",choices=("off","hold","velocity","gap"),default="off")
    for cmd in ("inspect","consume","status","history"):
        p = sub.add_parser(cmd)
        p.add_argument("archive",type=Path)
        p.add_argument("--sha256",required=True)
        if cmd in ("consume","status"):
            p.add_argument("--journal",type=Path,required=True)
            p.add_argument("--source",required=True)
        if cmd in ("consume","history"):
            p.add_argument("--generation",type=int,required=True)
        if cmd=="consume":
            p.add_argument("--producer",type=Path,required=True)
            p.add_argument("--create",action="store_true")
            p.add_argument("--retry-unknown",action="store_true")
            p.add_argument("--limit",type=int,default=100000)
        if cmd=="status":
            p.add_argument("--receipt",type=int)
        if cmd=="history":
            p.add_argument("--events",type=Path,required=True)
            p.add_argument("--copies",type=Path,required=True)
            p.add_argument("--at-ns",type=int,required=True)
            p.add_argument("--allow-hints",action="store_true")
    a = parser.parse_args()
    if a.command=="demo":
        exe=a.producer.resolve(strict=True)
        a.directory.mkdir()
        raw=fixture(exe,"archive")
        recording(raw)
        with (a.directory/"room.rvr").open("xb") as out:
            out.write(raw)
        emit(mode="archive",sha256=hashlib.sha256(raw).hexdigest(),archive_B=len(raw))
        if a.policy!="off":
            for arg,name in (("events","events.rdn"),("copies","copies.rvf")):
                data=fixture(exe,arg,a.policy)
                with (a.directory/name).open("xb") as out:
                    out.write(data)
                emit(mode=arg,size_B=len(data))
        return
    snap=Snapshot.open(a.archive,a.sha256)
    if a.command=="inspect":
        rows=recording(snap.raw)
        emit(mode="archive",sha256=snap.sha256,count=len(rows),last=asdict(rows[-1]),archive_B=len(snap.raw))
    elif a.command=="history":
        view=snap.history(a.events,a.copies,generation=a.generation,allow_hints=a.allow_hints)
        state,copy,hint=view.at(a.at_ns)
        emit(mode="historical",state=state,copy=asdict(copy) if copy else None,
             hint=asdict(hint) if hint else None,application_B=view.application_bytes,
             settlements=[asdict(e) for e in view.events if e.kind in ("correction","invalidate")
                          and e.at_ns==a.at_ns and state not in ("cancelled","lease_expired")])
    else:
        consume=a.command=="consume"
        if consume:
            if a.limit<1 or not 0<a.generation<2**64:
                raise ValueError("invalid_options")
            exe=a.producer.resolve(strict=True)
        with snap.progress(a.source,a.journal,create=consume and a.create) as r:
            if consume:
                r.connect(exe,a.generation,retry_unknown=a.retry_unknown,snapshot=True)
                for _ in range(a.limit):
                    item=r.next()
                    if item is None:
                        break
                    emit(mode="measurement",sample=asdict(item.sample),key=r.receipt(item.sample.sequence).key)
                    emit(mode="receipt",receipt=asdict(r.confirm(item)))
            elif a.receipt is not None:
                emit(mode="receipt",receipt=asdict(r.receipt(a.receipt)))
            status=r.status()
        emit(mode="status",progress=status,logical_B=sum(v for k,v in status.items() if k.endswith("_B")))


if __name__=="__main__":
    try:
        main()
    except (ValueError,OSError,subprocess.SubprocessError) as exc:
        if isinstance(exc,FileNotFoundError):
            code="missing"
        elif isinstance(exc,FileExistsError):
            code="exists"
        elif isinstance(exc,(BrokenPipeError,subprocess.SubprocessError)):
            code="endpoint"
        elif isinstance(exc,ValueError):
            code=str(exc) if str(exc).isidentifier() else "invalid_input"
        else:
            code="io"
        print(json.dumps(dict(error=code,message=MESSAGES.get(code,
              "Rejected. Check schema, authorization and input files. 请核对版本、授权与输入文件。"))),file=sys.stderr)
        sys.exit(2)
