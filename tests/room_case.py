# SPDX-License-Identifier: MIT
"""CI entry. Default to the unchanged RNX1 fixture. No user-supplied commands."""
import os
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import room_nodes as lab


if __name__=="__main__":
    lab.isolation()
    if os.environ.get("ROVE_SHARED")=="true":
        if os.environ.get("ROVE_OVERLAP")=="true":
            raise SystemExit("select one comparison")
        from room_shared import main
        main()
    elif os.environ.get("ROVE_OVERLAP")=="true":
        from room_overlap import main
        main()
    else:
        lab.main()
