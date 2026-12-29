# SPDX-License-Identifier: MIT
"""RN1 local finite lab session. Use only a trusted, self-built producer."""
import argparse
from pathlib import Path
import subprocess
import sys
import threading
import time
import zlib

if __package__:
    from . import rove_node as rn
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import rove_node as rn


class Incomplete(Exception):
    """EOF or exit without a verified completion."""


def receive(lines, node, writer, emit, wait):
    """Events are provisional. Return only after the producer exits cleanly."""
    expected = [60, 30, 6]
    counts = [0, 0, 0]
    crc = size = 0
    header = next(lines, b"")
    if not header.endswith(b"\n"):
        raise Incomplete("missing_header")
    if header != b"RN1-BEGIN lab 60 30 6\n":
        raise ValueError("unexpected_contract")
    size += len(header)
    for line in lines:
        size += len(line)
        if not line.endswith(b"\n"):
            raise Incomplete("truncated_line")
        if line.startswith(b"RN1-END "):
            if counts != expected:
                raise ValueError("missing_frames")
            if line != f"RN1-END lab {crc}\n".encode():
                raise ValueError("checksum_mismatch")
            if next(lines, None) is not None:
                raise ValueError("trailing_data")
            if wait() != 0:
                raise Incomplete("producer_exit")
            return dict(counts=counts, pipe_B=size, sha256=writer.digest.hexdigest())
        k = rn.decode(line)["kind"]-1
        counts[k] += 1
        if counts[k] > expected[k]:
            raise ValueError("too_many_frames")
        events = node.feed(line)
        writer.append(line)
        crc = zlib.crc32(line, crc)
        # A callback can revoke a field between events derived from one row.
        for event in events:
            if not node.closed and event["kind"] in node.intents:
                emit(event)
        if node.closed:
            raise Incomplete("consumer_closed")
    raise Incomplete("missing_end")


def peak():
    if sys.platform == "linux":
        return int(next(line.split()[1] for line in Path("/proc/self/status").read_text().splitlines()
                        if line.startswith("VmHWM:")))*1024
    if sys.platform == "win32":
        import ctypes as c
        counters = (c.c_size_t*9)()
        counters[0] = c.sizeof(counters)
        if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1), c.byref(counters), c.sizeof(counters)):
            return counters[1]
    return None


def run(exe, path, node, output):
    """Return the receipt after the archive closes. Caller owns the output."""
    def emit(item):
        output.write(rn.encode(item))
        output.flush()

    try:
        with path.open("xb") as archive:
            writer = rn.Recorder(archive)
            with subprocess.Popen([str(exe.resolve(strict=True)), "--sealed"],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as child:
                timer = threading.Timer(30, child.kill)
                timer.start()
                try:
                    stream = iter(lambda: child.stdout.readline(129), b"")
                    result = receive(stream, node, writer, emit, child.wait)
                finally:
                    timer.cancel()
                    if child.poll() is None:
                        child.kill()
            writer.finish()
    except BaseException:
        for event in node.close("fault"):
            emit(event)
        raise
    for event in node.close("disconnect"):
        emit(event)
    return node.event("receipt", state="complete", **result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("producer", type=Path)
    p.add_argument("archive", type=Path)
    p.add_argument("--assist", action="store_true")
    p.add_argument("--stats", action="store_true")
    args = p.parse_args()
    node = rn.lab(args.assist)
    try:
        receipt = run(args.producer, args.archive, node, sys.stdout.buffer)
    except (Incomplete, OSError, ValueError) as exc:
        state = "rejected" if isinstance(exc, ValueError) else "unknown"
        reason = "io_error" if isinstance(exc, OSError) else str(exc)
        receipt = node.event("receipt", state=state, reason=reason)
    sys.stdout.buffer.write(rn.encode(receipt))
    sys.stdout.buffer.flush()
    if args.stats:
        print(time.process_time_ns(), peak(), file=sys.stderr)
    sys.exit(0 if receipt["state"] == "complete" else 2)
