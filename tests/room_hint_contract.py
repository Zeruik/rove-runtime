# SPDX-License-Identifier: MIT
from dataclasses import replace
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/"tests")]
from tools import room_hint as h
from room_hint_verify import verify


def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(",",":")).encode()


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("accepted")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    assert verify(wire(h.audit())) == "disabled"
    reject(lambda:h.audit(model="hold-v2"))
    for value in (-1, True, 101, 1.0):
        reject(lambda:h.Budget(verified_pct=value))
    with patch.object(h, "PIN", "0"*64):
        reject(h.audit)
    profile = h.Budget(extra_bytes=2415, max_mc=2100, max_mrh=3100, verified_pct=50)
    for b in [h.Budget(), profile, replace(profile, clock_ns=199999),
              replace(profile, verified_pct=51), replace(profile, extra_bytes=2414),
              replace(profile, max_mc=2099, max_mrh=3099), replace(profile, verified_pct=0)]:
        result = h.audit(model="hold-v1", budget=b)
        assert verify(wire(result)) == "abstain"
        assert "m%RH/coverage" in result["reasons"]
    original = wire(result)
    for key,value in [("assessment","review_only"),("retry",True),("processing","confirmed"),
                      ("hintsEmitted",1),("source",""),("measured",42),("schema","RHA2"),
                      ("selected","forecast"),("reasons",[])]:
        reject(lambda:verify(wire(dict(result, **{key:value}))))
    for field in ("issue","target","expiry","map_ready","reader_visible","capture","source_visible"):
        altered = json.loads(original)
        altered["timeChecks"][0][field] += 1
        reject(lambda:verify(wire(altered)))
    reject(lambda:verify(original[:-1]))
    reject(lambda:verify(original+b" "*32769))
    w = h.window("reference",0)
    for field, value, expected in [("map_ready",None,"map_unavailable"),
            ("map_ready",w.issue+1,"map_unavailable"),("reader_visible",3199999,"order_unknown"),
            ("reader_visible",w.issue+1,"visibility_unknown"),("issue",9800000,"expired_source"),
            ("target",w.issue+200000,"target_unknown"),("expiry",w.expiry+1,"bad_expiry")]:
        assert replace(w, **{field:value}).check(profile) == expected
    print(sys.platform, "RHA1 disabled + seven budgets, 18 inconsistent reports rejected, boundaries OK")
