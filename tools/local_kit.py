# SPDX-License-Identifier: MIT
"""Stage an offline, source-only RGD1/RFM1 development tree in a fresh directory."""
from hashlib import sha256
from pathlib import Path
import sys

FILES = """LICENSE NOTICE
include/rove/runtime.hpp include/rove/wire.hpp include/rove/local_graph.hpp
examples/local_graph.cpp tools/rove_graph.py tools/rove_node.py tools/rove_local.py
tools/rove_fanout.py tests/fanout.py tests/reader_isolation.py
docs/RFC-009.md docs/RFC-010.md""".split()


def stage(target):
    root = Path(__file__).resolve().parents[1]
    target.mkdir()
    (target / "build").mkdir()
    manifest = []
    for name in sorted(FILES):
        data = (root / name).read_bytes()
        path = target / name
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as output:
            output.write(data)
        manifest.append(f"{sha256(data).hexdigest()}  {name}\n")
    with (target / "SHA256SUMS").open("x", encoding="ascii", newline="\n") as out:
        out.writelines(manifest)
    print(sha256("".join(manifest).encode()).hexdigest())


if __name__ == "__main__":
    stage(Path(sys.argv[1]))
