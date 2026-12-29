# SPDX-License-Identifier: MIT
"""Portable SDK switch and rollback. Trusted H3 CLI and local synthetic fixtures only."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile


def main(folder,kit,old,producer):
    raw=folder/"room/room.rvr"
    digest=hashlib.sha256(raw.read_bytes()).hexdigest()
    journal=folder/"switch.rcp"
    assert not journal.exists()
    gen1=[sys.executable,"-I","-B",str(old),str(raw),str(journal),"--source","switch"]
    def call(cmd):
        proc=subprocess.run(cmd,capture_output=True,check=True,timeout=15)
        return [json.loads(s) for s in proc.stdout.splitlines()]
    a=call(gen1+["--producer",str(producer),"--generation","1","--limit","6","--create"])
    assert a[-1]["confirmed"]==6
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        dest=Path(temp)
        with zipfile.ZipFile(kit) as z:
            assert all((dest/n).resolve().is_relative_to(dest) for n in z.namelist())
            z.extractall(dest)
        cmd=[sys.executable,"-I","-B",str(dest/"run.py"),"consume",str(raw),"--sha256",digest,
             "--source","switch","--journal",str(journal),"--generation","2","--limit","7",
             "--producer",str(folder/"独立 SDK"/("room-pull.exe" if sys.platform=="win32" else "room-pull"))]
        b=call(cmd)
        assert b[-1]["progress"]["confirmed"]==13
        before=journal.read_bytes()
    assert not dest.exists() and journal.read_bytes()==before
    c=call(gen1+["--producer",str(producer),"--generation","3"])
    assert c[-1]["confirmed"]==20 and hashlib.sha256(raw.read_bytes()).hexdigest()==digest
    seq=[x["sample"]["sequence"] for x in a+b+c if "sample" in x]
    assert seq==list(range(1,21))
    print(json.dumps(dict(host=sys.platform,confirmed=[6,13,20],sequence=seq,archive=digest,
                          preserved_on_portable_removal=True,final_journal_B=journal.stat().st_size)))


if __name__=="__main__":
    if not __debug__ or len(sys.argv)!=5:
        raise SystemExit("sdk_switch.py extracted-test-directory kit.zip H3-cli RQP1-producer")
    main(*(Path(v).resolve(strict=True) for v in sys.argv[1:]))
