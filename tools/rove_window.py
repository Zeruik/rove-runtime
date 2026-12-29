# SPDX-License-Identifier: MIT
"""RWI1. Local synthetic temperature history only. H4 wire and journals."""
import argparse
from dataclasses import asdict, dataclass, replace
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
    from .rove_progress import Progress
    from .rove_reader import Measurement, checked, local, MAX_RECORD, recording, require
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from rove_progress import Progress
    from rove_reader import Measurement, checked, local, MAX_RECORD, recording, require

WIDTH = 64
STEP = WIDTH * 48
PREFIX = struct.Struct("<4s32s32s16s")


def digest(data):
    return hashlib.sha256(data).digest()


def block(data):
    return data + struct.pack("<I", zlib.crc32(data))


def identity(source, archive_sha):
    require(isinstance(source, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,96}", source), "source")
    require(isinstance(archive_sha, str) and re.fullmatch("[0-9a-f]{64}", archive_sha), "archive_pin")
    return digest(source.encode()), bytes.fromhex(archive_sha)


def catalog(raw, source, archive_sha):
    src, expected = identity(source, archive_sha)
    require(digest(raw) == expected, "archive_digest")
    recording(raw)
    return PREFIX.pack(b"RWI1", src, expected, raw[:16])+b"".join(
        digest(raw[i:i+STEP]) for i in range(16, len(raw), STEP))


def build(archive, index, source, archive_sha):
    raw = local(archive, MAX_RECORD)
    data = catalog(raw, source, archive_sha)
    with index.open("xb") as out:
        require(out.write(data) == len(data), "index_write")
        out.flush()
        os.fsync(out.fileno())
    return dict(schema="RWI1", index_sha=digest(data).hex(),
                archive_read_B=len(raw), index_written_B=len(data))


def read_chunk(path, header, count, offset, length):
    require(stat.S_ISREG(os.lstat(path).st_mode), "regular_file_required")
    flags = getattr(os,"O_NOFOLLOW",0) | getattr(os,"O_NONBLOCK",0)
    with open(path, "rb", buffering=0, opener=lambda p,f: os.open(p,f|flags)) as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_size == 16+48*count, "archive_size")
        require(f.read(16) == header, "archive_header")
        f.seek(16+offset)
        chunk = f.read(length)
        require(len(chunk) == length, "short_read")
        return chunk


@dataclass(frozen=True)
class History:
    generation: int
    sample: Measurement


class Window:
    """One journal per (consumer, source, archive, zero-based chunk)."""
    def __init__(self, archive, journal, source, archive_sha, chunk, *,
                 consumer, create=False, index=None, index_sha=None):
        require(isinstance(consumer, str) and re.fullmatch(r"[A-Za-z0-9._-]{1,96}", consumer),
                "consumer")
        require(type(chunk) is int and 0 <= chunk < 1563, "chunk")
        src, expected = identity(source, archive_sha)
        self.base = chunk*WIDTH
        offset = self.base*48
        self.index_bytes = 0
        if index is None:
            require(index_sha is None, "index_pair")
            raw = local(archive, MAX_RECORD)
            directory = catalog(raw, source, archive_sha)
            selected = raw[16+offset:16+offset+STEP]
            self.archive_bytes = len(raw)
            self.scope = "full"
        else:
            directory = local(index, PREFIX.size+1563*32)
            require(digest(directory).hex() == index_sha, "index_pin")
            self.index_bytes = len(directory)
            magic, origin, pin, header = PREFIX.unpack_from(directory) if len(directory)>=PREFIX.size else (None,)*4
            require((magic, origin, pin) == (b"RWI1",src,expected), "index_identity")
            tag, width, count = checked(header, "<4sII")
            require(tag == b"RVR1" and width == 48 and self.base < count <= 100000, "index_bounds")
            require(len(directory) == PREFIX.size+32*((count+WIDTH-1)//WIDTH), "index_size")
            selected = read_chunk(archive,header,count,offset,min(STEP,48*count-offset))
            self.archive_bytes = 16+len(selected)
            self.scope = "window"
        pos = PREFIX.size+32*chunk
        require(selected and digest(selected) == directory[pos:pos+32], "chunk_digest")
        # H4 requires sequence 1..N. Only the temporary IPC copy is rebased.
        frames = []
        for i in range(len(selected)//48):
            frame = selected[48*i:48*i+48]
            require(struct.unpack_from("<Q",frame,12)[0] == self.base+i+1, "original_sequence")
            frames.append(block(frame[:12]+struct.pack("<Q",i+1)+frame[20:44]))
        packet = block(struct.pack("<4sII",b"RVR1",48,len(frames)))+b"".join(frames)
        self._pending = None
        self._grant = None
        binding = digest(directory)+struct.pack("<I",chunk)+consumer.encode()
        key = "RWI1."+digest(binding).hex()
        self._log = Progress(packet,key,journal,create=create)

    def status(self):
        state = self._log.status()
        state["packet_B"] = state.pop("archive_B")
        state["scope"] = self.scope
        state["base"] = self.base
        state["archive_read_B"] = self.archive_bytes
        state["index_read_B"] = self.index_bytes
        state["logical_B"] = sum(v for k,v in state.items() if k.endswith("_B") and k!="packet_B")
        if state["unknown"] is not None:
            state["unknown"] += self.base
        state["schema"] = "RWI1"
        return state

    def receipt(self, sequence):
        require(type(sequence) is int, "sequence")
        receipt = self._log.receipt(sequence-self.base)
        return replace(receipt, key=receipt.key.rsplit("/",1)[0]+"/"+str(sequence),
                       sequence=sequence)

    def connect(self, exe, generation, *, retry_unknown=False):
        self._log.connect(exe, generation, snapshot=True, retry_unknown=retry_unknown)

    def next(self):
        require(self._pending is None, "confirm_first")
        item = self._log.next()
        if item is None:
            return None
        self._grant = item
        self._pending = History(item.generation, replace(item.sample, sequence=self.base+item.sample.sequence))
        return self._pending

    def confirm(self, item):
        require(item is not None and item is self._pending, "invalid_receipt")
        receipt = self._log.confirm(self._grant)
        self._pending = self._grant = None
        return self.receipt(self.base+receipt.sequence)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self._pending = self._grant = None
        self._log.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("source")
    p.add_argument("archive_sha")
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("build").add_argument("index", type=Path)
    q = sub.add_parser("read")
    q.add_argument("producer", type=Path)
    q.add_argument("journal", type=Path)
    q.add_argument("chunk", type=int)
    q.add_argument("generation", type=int)
    q.add_argument("--consumer", required=True)
    q.add_argument("--limit", type=int, default=64)
    q.add_argument("--create", action="store_true")
    q.add_argument("--retry-unknown", action="store_true")
    q.add_argument("--window", nargs=2, metavar=("INDEX","TRUSTED_INDEX_SHA"))
    args = p.parse_args()
    try:
        if args.action == "build":
            print(json.dumps(build(args.archive,args.index,args.source,args.archive_sha)))
            return
        require(1 <= args.limit <= WIDTH, "limit")
        index, pin = args.window or (None,None)
        with Window(args.archive,args.journal,args.source,args.archive_sha,args.chunk,
                    consumer=args.consumer,create=args.create,index=index,index_sha=pin) as reader:
            reader.connect(args.producer,args.generation,retry_unknown=args.retry_unknown)
            for _ in range(args.limit):
                item = reader.next()
                if not item:
                    break
                print(json.dumps(dict(event="history",**asdict(item))),flush=True)
                reader.confirm(item)
            result = reader.status()
        print(json.dumps(result))
    except (OSError,ValueError) as exc:
        p.error(str(exc) if isinstance(exc,ValueError) else "local_io_or_busy")


if __name__ == "__main__":
    main()
