# SPDX-License-Identifier: MIT
"""Run the preregistered matrix. Print one JSON line per fresh process."""
import json
import subprocess
import sys
from pathlib import Path

if len(sys.argv) != 2:
    raise SystemExit("usage: ppc_trials.py path-to-matrix")
exe = Path(sys.argv[1]).resolve(strict=True)
if sys.platform == "win32":
    system = "windows"
elif sys.platform == "linux" and "microsoft" in Path("/proc/sys/kernel/osrelease").read_text().lower():
    system = "wsl"
else:
    system = sys.platform
modes = ["observations", "persistence", "velocity", "guarded"]
for j, seed in enumerate((11, 37, 83)):
    for mode in modes[j:] + modes[:j]:
        row = json.loads(subprocess.check_output([exe, mode, str(seed)], timeout=20))
        if row["mode"] != mode or row["seed"] != seed:
            raise ValueError("trial identity")
        print(json.dumps(dict(os=system, **row), separators=(",", ":")), flush=True)
