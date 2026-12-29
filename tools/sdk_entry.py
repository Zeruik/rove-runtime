# SPDX-License-Identifier: MIT
"""Rove local recording SDK. Trusted files and executables only."""
from dataclasses import dataclass
import hashlib
import re

from .rove_reader import MAX_RECORD, MAX_CONTROL, local, recording, replay, require
from .rove_progress import Progress
from .rove_pull import Reader

__all__ = ["Snapshot", "Progress", "Reader", "recording"]
SCHEMA = "rove-sdk/H4"


@dataclass(frozen=True, slots=True)
class Snapshot:
    raw: bytes
    sha256: str

    def __post_init__(self):
        require(type(self.raw) is bytes and len(self.raw) <= MAX_RECORD, "record_size")
        require(type(self.sha256) is str and re.fullmatch("[0-9a-f]{64}",self.sha256)
                and hashlib.sha256(self.raw).hexdigest()==self.sha256, "archive_digest")
        recording(self.raw)

    @classmethod
    def open(cls, path, expected_sha256):
        return cls(local(path,MAX_RECORD),expected_sha256)

    def progress(self, source, journal, *, create=False):
        return Progress(self.raw,source,journal,create=create)

    def history(self, events, copies, *, generation, allow_hints=False, budget=936):
        # An explicit, separate historical authorization. No automatic sidecar discovery.
        require(type(budget) is int and 144 <= budget <= MAX_CONTROL, "local_budget")
        return replay(self.raw,local(events,min(budget,MAX_CONTROL)),local(copies,MAX_RECORD),
                      generation=generation,allow_hints=allow_hints,budget=budget)
