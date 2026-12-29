# SPDX-License-Identifier: MIT
"""RCP1 local receipt journal for one trusted RQP1 reader. Python 3.10+."""
import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import zlib

if __package__:
    from .rove_pull import Reader
    from .rove_reader import MAX_RECORD, local, require
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from rove_pull import Reader
    from rove_reader import MAX_RECORD, local, require

HEADER = struct.Struct("<4s4s4s32s32s")
ENTRY = struct.Struct("<4sQI32s")
LIMIT = 400_000
ZERO = bytes(32)


def digest(data):
    return hashlib.sha256(data).digest()


def lock(fd):
    if os.name == "nt":
        import msvcrt
        os.lseek(fd, 0, os.SEEK_SET)
        msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)


@dataclass(frozen=True, slots=True)
class Receipt:
    key: str
    sequence: int
    state: str
    generation: int


class Progress:
    """Single owner, one grant per open. A new grant is always explicit."""

    def __init__(self, archive, source, path, *, create=False):
        require(type(source) is str and re.fullmatch(r"[a-zA-Z0-9._-]{1,96}", source), "source")
        require(type(create) is bool, "create")
        self._reader = Reader(archive)
        self._header = HEADER.pack(b"RCP1",b"RVR1",b"RQP1",digest(source.encode()),digest(archive))
        self._identity = digest(self._header).hex()
        self._done = []
        self._unknown = self._generation = self._crc = 0
        self._active = self._failed = False
        self._read = self._written = 0
        self._flags = os.O_RDWR | getattr(os,"O_BINARY",0) | getattr(os,"O_NOFOLLOW",0)
        if not create:
            require(stat.S_ISREG(os.lstat(path).st_mode), "regular_journal")
        flags = self._flags | (os.O_CREAT | os.O_EXCL if create else 0)
        self._fd = os.open(path, flags, 0o600)
        try:
            require(stat.S_ISREG(os.fstat(self._fd).st_mode), "regular_journal")
            lock(self._fd)
            if create:
                self._append(self._header)
            else:
                self._load()
                # A previous sync may have failed after a complete write.
                # Never expose a recovered receipt until this barrier succeeds.
                os.fsync(self._fd)
            self._reader._confirmed = len(self._done)
            self._reader._generation = self._generation
        except BaseException:
            os.close(self._fd)
            raise

    def _frame(self, n):
        pos = 16+48*(n-1)
        return digest(self._reader._raw[pos:pos+48])

    def _load(self):
        size = os.fstat(self._fd).st_size
        tail = size-HEADER.size-4
        require(0 <= tail <= LIMIT*(ENTRY.size+4) and tail%(ENTRY.size+4)==0, "journal_size")
        os.lseek(self._fd,0,os.SEEK_SET)
        with os.fdopen(self._fd,"rb",closefd=False) as stream:
            while self._read < size:
                nbytes = ENTRY.size if self._read else HEADER.size
                block = stream.read(nbytes+4)
                body = block[:-4]
                self._crc = zlib.crc32(body,self._crc)
                require(len(body)==nbytes and self._crc==int.from_bytes(block[-4:],"little"),
                        "journal_crc")
                if not self._read:
                    require(body==self._header, "source_archive_or_version")
                else:
                    kind, gen, n, frame = ENTRY.unpack(body)
                    self._apply(kind,gen,n,frame)
                self._read += len(block)
        require(os.lseek(self._fd,0,os.SEEK_END)==size, "journal_changed")

    def _apply(self, kind, gen, n, frame):
        count = len(self._done)
        require(count < len(self._reader._samples), "after_complete")
        if kind == b"OPEN":
            require(gen > self._generation and n==count and frame==ZERO, "grant_order")
            self._generation = gen
            return
        require(gen and gen==self._generation and n==count+1 and frame==self._frame(n),
                "history_conflict")
        if kind == b"PEND":
            require(self._unknown != gen, "duplicate_pending")
            self._unknown = gen
        else:
            require(kind==b"DONE" and self._unknown==gen, "invalid_confirmation")
            self._done.append(gen)
            self._unknown = 0

    def _append(self, body):
        try:
            crc = zlib.crc32(body,self._crc)
            block = body+struct.pack("<I",crc)
            expected = self._read+self._written
            require(expected+len(block) <= HEADER.size+4+LIMIT*(ENTRY.size+4), "journal_full")
            require(os.lseek(self._fd,0,os.SEEK_END)==expected, "journal_changed")
            n = os.write(self._fd,block)
            self._written += n
            if n!=len(block):
                raise OSError("short_journal_write")
            os.fsync(self._fd)
            self._crc = crc
            if len(body)==ENTRY.size:
                self._apply(*ENTRY.unpack(body))
        except BaseException:
            self._failed = True
            raise

    def _check(self):
        require(self._fd is not None and not self._failed, "reopen_required")

    @property
    def confirmed(self):
        self._check()
        return len(self._done)

    def receipt(self,n):
        self._check()
        require(type(n) is int and 1<=n<=len(self._reader._samples), "sequence")
        if n<=self.confirmed:
            state, generation = "confirmed", self._done[n-1]
        elif n==self.confirmed+1 and self._unknown:
            state, generation = "unknown", self._unknown
        else:
            state, generation = "not_delivered", 0
        return Receipt(f"{self._identity}/{n}",n,state,generation)

    def status(self):
        n = self.confirmed
        return dict(schema="RCP1", identity=self._identity, confirmed=n, last_generation=self._generation,
                    unknown=n+1 if self._unknown else None, total=len(self._reader._samples),
                    archive_B=len(self._reader._raw), journal_read_B=self._read,
                    journal_written_B=self._written, credit_B=self._reader.sent,
                    reply_B=self._reader.received, snapshot_B=self._reader.uploaded,
                    echo_B=self._reader.echoed)

    def connect(self, exe, generation, *, retry_unknown=False, snapshot=False):
        require(type(snapshot) is bool, "snapshot_option")
        self._check()
        require(not self._active and self.confirmed<len(self._reader._samples), "session")
        require(type(generation) is int and self._generation<generation<2**64, "generation")
        require(retry_unknown is True or not self._unknown, "unknown_requires_explicit_retry")
        self._append(ENTRY.pack(b"OPEN",generation,self.confirmed,ZERO))
        self._reader.connect(exe,generation,snapshot=snapshot)
        self._active = True

    def next(self):
        self._check()
        require(self._active, "not_granted")
        if self.confirmed == len(self._reader._samples):
            return None
        # Leave room for a full pending/confirmation pair before requesting work.
        require(self._read+self._written+2*(ENTRY.size+4) <= HEADER.size+4+LIMIT*(ENTRY.size+4),
                "journal_full")
        item = self._reader.next()
        n = item.sample.sequence
        self._append(ENTRY.pack(b"PEND",self._generation,n,self._frame(n)))
        return item

    def confirm(self,item):
        self._check()
        require(self._active and item is not None and item is self._reader._pending, "invalid_receipt")
        n = item.sample.sequence
        self._append(ENTRY.pack(b"DONE",self._generation,n,self._frame(n)))
        self._reader.confirm(item)
        return self.receipt(n)

    def close(self):
        if self._fd is not None:
            fd, self._fd = self._fd, None
            try:
                self._reader.close(abort=self._failed)
            finally:
                os.close(fd)

    def __enter__(self):
        self._check()
        return self

    def __exit__(self, *_):
        self.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("journal",type=Path)
    p.add_argument("--source",required=True)
    p.add_argument("--create",action="store_true")
    p.add_argument("--producer",type=Path)
    p.add_argument("--generation",type=int)
    p.add_argument("--retry-unknown",action="store_true")
    p.add_argument("--receipt",type=int)
    p.add_argument("--limit",type=int,default=100000)
    args = p.parse_args()
    try:
        require((args.producer is None)==(args.generation is None) and args.limit>0, "options")
        with Progress(local(args.archive,MAX_RECORD),args.source,args.journal,create=args.create) as r:
            if args.producer:
                r.connect(args.producer,args.generation,retry_unknown=args.retry_unknown)
                for _ in range(args.limit):
                    item = r.next()
                    if item is None:
                        break
                    print(json.dumps(dict(sample=asdict(item.sample))),flush=True)
                    print(json.dumps(asdict(r.confirm(item))),flush=True)
            if args.receipt is not None:
                print(json.dumps(asdict(r.receipt(args.receipt))))
            print(json.dumps(r.status()))
    except (OSError, ValueError) as exc:
        p.error(str(exc) if isinstance(exc,ValueError) else "local_io_or_busy")


if __name__=="__main__":
    main()
