# SPDX-License-Identifier: MIT
"""RCS1 continuous verified history. Trusted synthetic local RVR1 only."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import zlib

if __package__:
    from . import rove_window as w, rove_progress as log
    from .rove_pull import Reader, Delivery
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rove_window as w
    import rove_progress as log
    from rove_pull import Reader, Delivery


def binding(source, consumer):
    a, _ = w.identity(source, "0"*64)
    b, _ = w.identity(consumer, "0"*64)
    return "RCS1."+w.digest(a+b).hex()


def verified(path, source, pin):
    raw = w.local(path, w.MAX_RECORD)
    _, expected = w.identity(source, pin)
    w.require(w.digest(raw) == expected, "archive_digest")
    return raw  # Progress parses every frame before opening a journal.


class _Segments:
    """RCP1 internal reader adapter with global cursor and bounded snapshots."""
    def __init__(self, original):
        self._raw, self._samples = original._raw, original._samples
        self._confirmed, self._generation = original.confirmed, original._generation
        self._pending = self.peer = self.local = None
        self.sent = self.received = self.uploaded = self.echoed = self.blocks = 0
        self.failed = False

    def connect(self, exe, generation, *, snapshot):
        w.require(snapshot and generation > self._generation, "snapshot_required")
        self.exe, self._generation = Path(exe).resolve(strict=True), generation
        self._open()

    def _open(self):
        start = self._confirmed
        stop = min(len(self._samples), (start//w.WIDTH+1)*w.WIDTH)
        body = bytearray(w.block(struct.pack("<4sII",b"RVR1",48,stop-start)))
        for i in range(start,stop):
            offset = 16+48*i
            frame = self._raw[offset:offset+48]
            body.extend(w.block(frame[:12]+struct.pack("<Q",i-start+1)+frame[20:44]))
        self.peer = Reader(bytes(body))
        try:
            self.peer.connect(self.exe,self._generation,snapshot=True)
        finally:
            self.uploaded += self.peer.uploaded
            self.echoed += self.peer.echoed
        self.blocks += 1

    def next(self):
        w.require(not self.failed and self._pending is None, "confirm_or_reopen")
        try:
            if self.peer.confirmed == len(self.peer._samples):
                self.peer.close()
                self._open()
            before = self.peer.sent, self.peer.received
            try:
                self.local = self.peer.next()
            finally:
                self.sent += self.peer.sent-before[0]
                self.received += self.peer.received-before[1]
            original = self._samples[self._confirmed]
            sample = self.local.sample
            w.require((sample.capture_ns,sample.celsius,sample.variance) ==
                      (original.capture_ns,original.celsius,original.variance), "sample_mismatch")
            self._pending = Delivery(self._generation,original)
            return self._pending
        except BaseException:
            self.failed = True
            raise

    def confirm(self, item):
        w.require(item is self._pending and item is not None, "invalid_receipt")
        self.peer.confirm(self.local)
        self._confirmed += 1
        self._pending = self.local = None

    def close(self, *, abort=False):
        self.failed = True
        if self.peer is not None:
            self.peer.close(abort=abort)


class Continuous(log.Progress):
    """One full validation per open. Reopen after any transport failure."""
    def __init__(self, archive, pin, source, consumer, path, *, create=False, whole=False):
        w.require(type(whole) is bool, "whole_option")
        self.whole = whole
        raw = verified(archive,source,pin)
        super().__init__(raw,binding(source,consumer),path,create=create)
        if not whole:
            self._reader = _Segments(self._reader)

    def connect(self, exe, generation, *, retry_unknown=False):
        super().connect(exe,generation,snapshot=True,retry_unknown=retry_unknown)

    def status(self):
        state = super().status()
        state.update(blocks=int(bool(self._reader.uploaded)) if self.whole else self._reader.blocks,
                     transfer=("whole" if self.whole else "bounded") if self._active else None,
                     scope="full",
                     logical_B=sum(v for k,v in state.items() if k.endswith("_B")))
        return state


def migrate(archive, pin, source, consumer, old, old_pin, target):
    """Explicit assignment of an independently pinned H4 source journal."""
    raw = verified(archive,source,pin)
    name = binding(source,consumer)
    with log.Progress(raw,source,old) as owner:
        state = owner.status()
        size = state["journal_read_B"]
        os.lseek(owner._fd,0,os.SEEK_SET)
        with os.fdopen(owner._fd,"rb",closefd=False) as stream:
            original = stream.read(size+1)
        w.require(len(original)==size and w.digest(original).hex()==old_pin, "legacy_pin")
        header = log.HEADER.pack(b"RCP1",b"RVR1",b"RQP1",w.digest(name.encode()),w.digest(raw))
        result = bytearray(w.block(header))
        crc = zlib.crc32(header)
        for pos in range(len(header)+4,size,log.ENTRY.size+4):
            entry = original[pos:pos+log.ENTRY.size]
            crc = zlib.crc32(entry,crc)
            result.extend(entry+struct.pack("<I",crc))
        # Never publish an incomplete copy or overwrite a destination.
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix="rove-copy-")
        try:
            with os.fdopen(fd,"wb") as out:
                w.require(out.write(result)==size, "short_copy")
                out.flush()
                os.fsync(out.fileno())
            with log.Progress(raw,name,tmp) as check:
                new_id = check.status()["identity"]
                for key in ("confirmed","unknown","last_generation"):
                    w.require(check.status()[key]==state[key], "migration_state")
            os.link(tmp,target)
        finally:
            os.unlink(tmp)
    return dict(h4_source=name,old_identity=state["identity"],new_identity=new_id,
                last_generation=state["last_generation"],confirmed=state["confirmed"],unknown=state["unknown"],
                archive_B=len(raw),legacy_read_B=2*size,copy_write_B=size,copy_check_B=size,
                logical_B=len(raw)+4*size)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("pin")
    p.add_argument("source")
    p.add_argument("consumer")
    p.add_argument("journal",type=Path)
    sub = p.add_subparsers(dest="action",required=True)
    m = sub.add_parser("migrate")
    m.add_argument("old",type=Path)
    m.add_argument("old_pin")
    sub.add_parser("status")
    r = sub.add_parser("read")
    r.add_argument("producer",type=Path)
    r.add_argument("generation",type=int)
    r.add_argument("--limit",type=int,default=64)
    r.add_argument("--whole",action="store_true",help="upload entire verified snapshot to one peer")
    r.add_argument("--create",action="store_true")
    r.add_argument("--retry-unknown",action="store_true")
    a = p.parse_args()
    params = a.archive,a.pin,a.source,a.consumer
    try:
        if a.action=="migrate":
            print(json.dumps(migrate(*params,a.old,a.old_pin,a.journal)))
            return
        with Continuous(*params,a.journal,create=getattr(a,"create",False),
                        whole=getattr(a,"whole",False)) as reader:
            if a.action=="read":
                w.require(1<=a.limit<=100000,"limit")
                reader.connect(a.producer,a.generation,retry_unknown=a.retry_unknown)
                for _ in range(a.limit):
                    item = reader.next()
                    if item is None:
                        break
                    print(json.dumps(dict(event="history",**asdict(item))),flush=True)
                    reader.confirm(item)
            status = reader.status()
        print(json.dumps(status))
    except (ValueError,OSError) as exc:
        p.error(str(exc) if isinstance(exc,ValueError) else "local_io_or_busy")


if __name__=="__main__":
    main()
