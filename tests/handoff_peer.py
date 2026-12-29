# SPDX-License-Identifier: MIT
"""Read a peer's handoff directory. Score AFTER equal-time cancellation."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from rove_reader import recording, ordinary, replay


def score(folder):
    def read(name):
        return (folder/name).read_bytes()

    raw = read("room.rvr")
    records = recording(raw)
    copies = ordinary(raw,read("ordinary.rvf"))
    assert len(records) == 20 and len(copies) == 18
    results = {}
    for name in ("ordinary","hold","velocity","decline"):
        stream = None
        if name != "ordinary":
            stream = replay(raw, read(name+".rdn"), b"" if name == "decline" else read("room.rvf"),
                            generation=1, allow_hints=name=="velocity")
        eligible = []
        for i in range(1,20):
            t = i*100_000_000 + 8_000_000
            if stream:
                state, value, hint = stream.at(t)
                if i == 19:
                    assert state == "cancelled" and value is None and hint is None
            else:
                # Ordinary frames carry no receipt/cancel metadata. Apply the same
                # synthetic visibility schedule and local cancellation explicitly.
                value = next((m for m in reversed(copies) if m.sequence <= i),None) if i<19 else None
            if value:
                assert value == records[value.sequence-1] and value.sequence != 5
                assert 0 <= t-value.capture_ns <= 350_000_000
                if abs(value.celsius-records[i-1].celsius) <= 0.25:
                    eligible.append(i)
        assert eligible == ([] if name=="decline" else list(range(1,19)))
        results[name] = eligible
    return results


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit("handoff_peer.py trusted-fixture-directory")
    print(json.dumps(dict(reader=sys.platform, qualified=score(Path(sys.argv[1])))))
