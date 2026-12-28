# SPDX-License-Identifier: MIT
"""Replay the nine seed-17 predictive traces against the published evidence."""
import hashlib
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/"tools"))
from ppc_demand import Dashboard, Demand, decode


def replay(folder):
    count = 0
    for line in (root/"evidence/ppc3.jsonl").read_bytes().splitlines():
        row = json.loads(line)
        if (row["os"], row["seed"], row["policy"]) != ("windows",17,"predictive"):
            continue
        stem = folder / f"17-{row['wave']}-{row['fault']}-predictive"
        raw = stem.with_suffix(".observed.jsonl").read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["archive_sha256"]:
            raise ValueError("observation archive mismatch")
        panel = Dashboard(Demand(policy="predictive",predict=True),allow_prediction=True)
        pending = None
        for record in raw.splitlines(keepends=True):
            obs = decode(record)
            i = obs["seq"]
            gap = row["fault"]=="outage" and 10 <= i%40 <= 14
            offset = len(panel.log)
            panel.tick(None if gap else obs, obs["capture"]+20000, final=i==601)
            for event in map(decode,panel.log[offset:]):
                if event["kind"]=="correction":
                    if (not pending or pending["seq"]!=event["seq"] or
                            pending["target"]!=event["target"] or event["target"]!=obs["capture"]):
                        raise ValueError("unmatched settlement")
                    if gap:
                        if event["op"]!="invalidate" or event["reason"]!="missing":
                            raise ValueError("false settlement")
                    else:
                        residual = [obs[k]-a for k,a in zip(("celsius","rh"),pending["estimate"])]
                        if (event["op"]!="resolve" or event["actual"]!=i or
                                event["residual"]!=residual or
                                event["miss"]!=(abs(residual[0])>0.25 or abs(residual[1])>1.5)):
                            raise ValueError("incorrect correction")
                    pending = None
                if event["kind"]=="prediction":
                    if (pending or gap or event["seq"]!=i or
                            not obs["visible"]<=event["issue"]<=event["visible"]<=event["target"]<event["expiry"]):
                        raise ValueError("noncausal hint")
                    pending = event
            if i<=600:
                panel.view(obs["capture"]+100000)
            if panel.used>4 or panel.sent>2048:
                raise ValueError("budget")
        if pending:
            raise ValueError("unresolved hint")
        trace = stem.with_suffix(".dashboard.jsonl").read_bytes()
        if trace != b"".join(panel.log) or len(trace)!=row["dashboard_bytes"]:
            raise ValueError("dashboard mismatch")
        count += 1
    if count != 9:
        raise ValueError("incomplete evidence")
    print("Nine predictive traces reproduced byte for byte")


if __name__=="__main__":
    replay(Path(sys.argv[1]))
