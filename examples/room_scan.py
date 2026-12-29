# SPDX-License-Identifier: MIT
"""Independent RRC1 file check. Fixed nine-row lab in one private workspace."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PIN = "820140ad08a68bb65303e1c8e534ce2c4f1b073e752c6c46e4abab645aa2810f"


def require(ok):
    if not ok:
        raise ValueError("invalid recovery set")


def scan(folder, session):
    require(folder.resolve()==folder and folder.parent==ROOT/"build"/"room-cuts")
    require(len(session)==32 and all(c in "0123456789abcdef" for c in session))
    files = {}
    for p in folder.iterdir():
        require(len(files)<12 and p.is_file() and p.resolve()==p and not p.is_symlink())
        with p.open("rb") as f:
            b = f.read(513)
        require(len(b)<=512)
        files[p.name]=b
    total=sum(map(len,files.values()))
    prior=files.pop("prior.rn1")
    require(sha256(prior).hexdigest()==PIN)
    lines=prior.splitlines(keepends=True)[1:-1]
    states=[]
    fragments=[]
    epoch=1
    for i, expected in enumerate(lines,1):
        a,b=files.pop(f"{i}.part",None),files.pop(f"{i}.row",None)
        require(a is None or b is None)
        data=b if b is not None else a
        if data is None:
            states.append("gap")
            continue
        # A new epoch can start only at row 6 after lost rows 4 and 5.
        if i==6 and states[3:5]==["gap","gap"]:
            epoch=2
        head=f"RRC1 {session} {epoch} {i} ".encode()
        complete=head+expected
        if b is not None:
            require(b==complete)
            states.append("committed")
            fragments.append(b[len(head):])
        else:
            require(i==3 and len(a)>len(head) and complete.startswith(a))
            states.append("uncommitted" if a==complete else "truncated")
    current=files.pop("current.rn1",None)
    require(not files)
    if current is not None:
        require(len(fragments)==9 and sha256(current).hexdigest()==PIN)
        require(current.splitlines(keepends=True)[1:-1]==fragments)
    return dict(states=states, stored=total, priorRows=9, currentRows=9 if current else None)


if __name__=="__main__":
    try:
        if len(sys.argv)!=2:
            raise ValueError()
        print(json.dumps(scan(Path.cwd(),sys.argv[1]),separators=(",",":")))
    except (ValueError,KeyError,OSError):
        sys.exit("RRC1 rejected")
