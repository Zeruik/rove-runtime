# SPDX-License-Identifier: MIT
"""RNX2. Bounded, single-owner comparison of two trusted history lanes."""
import json


def encode(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")


def source_key(lane,item):
    return encode(["RNX2",*lane,item["key"]])


def signature(kind,message):
    # Called only after RHC1 field validation. Publishing transport owns Header.seq.
    header=message["header"].copy()
    header.pop("seq",None)
    return encode([kind,dict(message,header=header)])


def valid(lane):
    return (type(lane) is tuple and len(lane)==3 and type(lane[0]) is str
            and all(type(x) is int for x in lane[1:]))


class Window:
    """Single owner. One immutable admission pair, no reuse, no receipt effects."""
    def __init__(self,epoch,item,kind):
        if type(epoch) is not int or epoch not in (1,2) or type(kind) is not int or kind not in (1,2):
            raise ValueError("bad_window")
        self.keys={(name,gen,kind):source_key((name,gen,kind),item)
                   for name,gen in (("a",epoch),("b",1))}
        self.expected=signature(kind,item["message"])
        self.state={lane:"pending" for lane in self.keys}

    def bare(self,kind,message):
        if signature(kind,message)!=self.expected:
            return "mismatch"
        # Both possible origins remain possible even after one was retired.
        return "ambiguous"

    def cancel(self,lane):
        if not valid(lane) or self.state.get(lane)!="pending":
            return False
        self.state[lane]="cancelled_unknown"
        return True

    def resolve(self,lane,key,kind,message):
        if not valid(lane):
            return "invalid_lane"
        if lane not in self.keys:
            return "wrong_lane_or_epoch"
        if self.state[lane]!="pending":
            return "duplicate" if self.state[lane]=="history_match" else self.state[lane]
        if type(key) is not bytes or self.keys[lane]!=key:
            return "missing_or_wrong_key"
        if signature(kind,message)!=self.expected:
            return "mismatch"
        self.state[lane]="history_match"
        return self.state[lane]

    def finish(self):
        for lane,state in self.state.items():
            if state=="pending":
                self.state[lane]="unresolved_unknown"
        return tuple(self.state.values())
