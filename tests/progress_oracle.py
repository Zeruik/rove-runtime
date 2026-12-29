# SPDX-License-Identifier: MIT
"""Independent RCP1 evidence checker. No Rove implementation imports."""
import hashlib
from pathlib import Path
import struct
import sys
import zlib


def check(folder,archive):
    data = archive.read_bytes()
    assert len(data)==976 and data[:4]==b"RVR1"
    header = b"RCP1RVR1RQP1"+hashlib.sha256(b"room.temperature").digest()+hashlib.sha256(data).digest()
    for name in ("normal","clean","before","processed","committed"):
        expected = bytearray()
        crc = 0

        def append(buf):
            nonlocal crc
            crc = zlib.crc32(buf,crc)
            expected.extend(buf+struct.pack("<I",crc))

        def entry(kind,session,n):
            frame = data[16+48*(n-1):16+48*n]
            append(struct.pack("<4sQI",kind,session,n)+(
                bytes(32) if kind==b"OPEN" else hashlib.sha256(frame).digest()))

        append(header)
        entry(b"OPEN",1,0)
        current = 1
        for n in range(1,21):
            if n==7 and name in ("before","processed"):
                entry(b"PEND",1,7)
                entry(b"OPEN",2,6)
                current = 2
            if n==8 and name in ("clean","committed"):
                entry(b"OPEN",2,7)
                current = 2
            entry(b"PEND",current,n)
            entry(b"DONE",current,n)
        assert (folder/(name+".rcp")).read_bytes()==expected, name
        print(name,len(expected),hashlib.sha256(expected).hexdigest())


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit("progress_oracle.py run-directory archive")
    check(Path(sys.argv[1]),Path(sys.argv[2]))
