# SPDX-License-Identifier: MIT
"""Single receiver authority for a local diagnostic display, no measurement API."""
AGE = 45_000_001


class Grant:
    def __init__(self):
        self.generation = 0
        self.state = "closed"
        self.reference = self.lower = self.upper = self.floor = 0
        self.high = {"t": (0, -1), "h": (0, -1)}

    def open(self, generation, floor_ns):
        if (self.state == "active" or type(generation) is not int or
                type(floor_ns) is not int or generation <= self.generation or
                floor_ns < self.upper):
            return False
        self.generation = generation
        self.reference = self.floor = self.lower = self.upper = floor_ns
        self.state = "active"
        return True

    def drop(self):
        self.state = "revoked"

    def fault(self):
        self.state = "unknown"
        return self.state

    def validate_mapping(self, reference, lower, upper):
        """Compare an independent local reference with the mapped interval.

        No assumed clock tolerance. Lose authority on disagreement or on an
        interval spanning a current item's entire permitted lifetime.
        """
        if self.state=="active" and (
                any(type(x) is not int for x in (reference,lower,upper))
                or reference < self.reference or lower < self.lower or upper < self.upper
                or not lower <= reference <= upper or upper-lower >= AGE):
            return self.fault()
        if self.state == "active":
            self.reference, self.lower, self.upper = reference, lower, upper
        return self.state

    def check(self, generation, topic, seq, stamp, deadline, lower, upper, kind="live"):
        if type(generation) is not int or generation != self.generation:
            return "generation"
        if self.state != "active":
            return self.state
        if (type(lower) is not int or type(upper) is not int or
                lower < self.lower or upper < self.upper or lower > upper
                or upper-lower >= AGE or upper < self.reference):
            return self.fault()
        self.lower, self.upper = lower, upper
        self.reference = max(self.reference, lower)
        if kind != "live":
            return "nonlive"
        if (topic not in self.high or any(type(x) is not int for x in (seq, stamp, deadline))
                or seq <= 0 or stamp < 0 or deadline != stamp+AGE):
            return "invalid"
        if stamp < self.floor:
            return "prior_capture"
        if stamp > lower:
            return self.fault()
        old, captured = self.high[topic]
        if seq <= old or stamp < captured:
            return "reordered"
        self.high[topic] = (seq, stamp)
        if lower >= deadline:
            return "expired"
        if upper >= deadline:
            return self.fault()
        return "accept"
