# SPDX-License-Identifier: MIT
"""Compile the fixed lesson in a disposable directory and compare it to a Python reference."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'rove_history.cpp'
DOCS = ('red fox', 'owl', 'sky blue', 'one two', 'ink')


def seal(payload):
    return payload + struct.pack('<I', zlib.crc32(payload))


def record(session, serial, produced, captured, expiry, algorithm, revisions):
    selected = [doc for doc, v in zip(DOCS, revisions) if v]
    count = sum(len(s.split()) if algorithm == 1 else len(s.encode()) for s in selected)
    fields = (17, captured, session, serial, 2, produced, expiry, algorithm, count, *revisions)
    return seal(struct.pack('<4s14Q', b'RTS1', *fields))


def pack(generation, rows, revoked=0):
    return seal(struct.pack('<4sBBHQQ', b'RTI1', len(rows), revoked, 0, 81, generation) + b''.join(rows))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check():
    a = record(72, 1, 4, 6, 30, 1, [2, 0, 3, 0, 1])
    b = record(72, 2, 8, 9, 30, 1, [2, 0, 4, 0, 1])
    c = record(73, 1, 10, 11, 24, 2, [1, 2, 1, 0, 0])
    rows = [a, b, c]
    expected = {g: pack(g, rows[:g], 2 if g == 4 else 0) for g in range(1, 5)}
    results = {}
    with tempfile.TemporaryDirectory(prefix='rove history ') as tmp:
        exe = Path(tmp) / ('history.exe' if os.name == 'nt' else 'history')
        subprocess.run(['g++', '-std=c++17', '-O2', '-Wall', '-Wextra', '-Wpedantic',
                        '-Werror', str(SOURCE), '-o', str(exe)], check=True, timeout=90, cwd=tmp)

        def run(args, data=b'', code=0):
            proc = subprocess.run([str(exe), *map(str, args)], input=data,
                                  capture_output=True, timeout=10, cwd=tmp)
            require(proc.returncode == code and (not proc.stderr or code == 2), (args, proc.returncode))
            return proc.stdout

        images = {g: run(['index-save', g]) for g in expected}
        require(images == expected, 'binary fixture mismatch')
        require(run(['snapshot']) == a, 'single snapshot mismatch')
        require(b'current=revalidated' in run(['recover', 17, 29, 2, 1, 21, 3, 40], a), 'legacy')
        require(run(['recover', 17, 29, 2, 1, 21, 3, 40], images[1], 3) ==
                b'reject=extra current=unknown\n', 'unexpected downgrade')

        def review(label, floor, g, i, now, status, past=None, data=None, load='loaded'):
            session, serial = [(72, 1), (72, 2), (73, 1)][i]
            args = ['review', floor, g, session, serial, now]
            if past is not None:
                args.append('--history')
            answer = run(args, images[g] if data is None else data, 0 if load == 'loaded' else 3).decode().strip()
            payload = [' 5 words (produced=4, original_end=30)', ' 5 words (produced=8, original_end=30)',
                       ' 18 bytes (produced=10, original_end=24)'][i]
            want = f'view={g} minimum={floor} load={load} id={session}.{serial} now={now} current={status}'
            if status == 'revalidated':
                want += payload
            if past is not None:
                want += ' history=' + past + (payload if past == 'available' else '')
            require(answer == want, (label, answer, want))
            results[label] = answer

        review('same-count-old', 3, 3, 0, 12, 'stale', 'available')
        review('same-count-new', 3, 3, 1, 12, 'revalidated')
        review('joint-rollback-with-independent-floor', 4, 3, 1, 12, 'unknown', 'unknown', load='below-floor')
        review('joint-rollback-including-floor-undetected', 3, 3, 1, 12, 'revalidated', 'available')
        review('missing-floor', 0, 3, 1, 12, 'unknown', load='no-floor')
        review('newer-floor', 5, 4, 2, 12, 'unknown', load='below-floor')
        review('revoked', 4, 4, 1, 12, 'revoked', 'revoked')
        review('no-revival', 4, 4, 0, 12, 'stale', 'available')
        review('other-session', 4, 4, 2, 23, 'revalidated')
        review('exclusive-end', 4, 4, 2, 24, 'expired', 'available')
        review('unavailable-before-capture', 4, 4, 2, 10, 'unknown')
        review('empty', 4, 4, 2, 12, 'unknown', data=b'', load='missing')
        review('wrong-generation', 4, 4, 2, 12, 'unknown', data=images[3], load='identity')
        review('short', 4, 4, 2, 12, 'unknown', data=images[4][:-1], load='length')
        review('damage', 4, 4, 2, 12, 'unknown', data=images[4][:-1]+bytes([images[4][-1]^1]), load='damage')
        review('unsupported', 4, 4, 2, 12, 'unknown', data=b'RTI2'+images[4][4:], load='format')
        require(run(['review', 4, 4, 73, 1, 12], images[4]+b'x', 3) ==
                b'load=invalid-stream current=unknown\n', 'excess input')
        require(not run(['review', -1, 4, 73, 1, 12], b'', 2), 'negative minimum')

        def load(g):
            crc = zlib.crc32(expected[g][:-4])
            return f'load 81 {g} {crc} {len(images[g])}\n'.encode() + images[g]

        def current(now, epoch=2, v1=2, v3=4, end3=35, api=1, active=72, clock=17, mask=21):
            return f'current 72 2 {active} {clock} {now} {epoch} {api} {mask} {v1} 0 {v3} 0 1 30 0 {end3} 0 40\n'.encode()

        for label, first, second, answer in [
            ('missing-source-retains-tick', current(30, v3=0), current(29), 'unknown'),
            ('missing-epoch-retains-tick', current(30, epoch=0), current(29), 'unknown'),
            ('missing-source-retains-expiry', current(12, v1=0, end3=13), current(13), 'expired'),
            ('missing-source-retains-revision', current(12, v1=0, v3=5), current(13), 'stale'),
            ('epoch-missing-shorter', current(12, epoch=0, end3=13), current(13), 'expired'),
            ('algorithm-missing-shorter', current(12, api=0, end3=13), current(13), 'expired'),
            ('epoch-missing-newer', current(12, epoch=0, v3=5), current(13), 'stale'),
            ('algorithm-missing-newer', current(12, api=0, v3=5), current(13), 'stale')
        ]:
            actual = run(['index', '--minimum', 3], load(3)+first+load(3)+second)
            require(actual == f'loaded 3 3\nunknown 3 3\nrepeated 3 3\n{answer} 3 3\n'.encode(), label)
            results[label] = answer
        for label, first in [
            ('foreign-clock', current(12, epoch=0, end3=13, clock=18)),
            ('foreign-session', current(12, api=0, v3=5, active=73)),
            ('unidentified-selection', current(12, mask=0, v3=5)),
            ('unknown-mask-high', current(12, mask=32, end3=13))
        ]:
            actual = run(['index', '--minimum', 3], load(3)+first+load(3)+current(13))
            require(actual == (b'loaded 3 3\nunknown 3 3\nrepeated 3 3\n'
                               b'revalidated 3 3 72 2 2 8 30 1 5 2 0 4 0 1\n'), label)
            results[label] = 'unrelated evidence ignored'
        ask = b'history 72 2 1\n'
        actual = run(['index', '--minimum', 4], load(4)+ask+load(3)+ask+load(4)+ask)
        require(actual == b'loaded 3 4\nrevoked 3 4\nbelow-floor 3 4\nunknown 3 4\nrepeated 3 4\nrevoked 3 4\n',
                'rollback or repeated restore')
        # Each valid cell in an existing prefix is immutable, including a withdrawn ID.
        def stamped(g, body):
            return f'load 81 {g} {zlib.crc32(body[:-4])} {len(body)}\n'.encode() + body

        for rejection, g, body in [
            ('resurrection', 5, pack(5, rows)),
            ('shrink', 5, pack(5, rows[:2], 2)),
            ('rewrite', 5, pack(5, [a, b, a], 2)),
            ('fork', 4, pack(4, rows))
        ]:
            result = run(['index'], load(4)+stamped(g, body)+ask)
            require(result == f'loaded 3 4\n{rejection} 3 4\nunknown 3 4\n'.encode(), rejection)
            results[rejection] = 'rejected, retained slots unreadable'
        for rejection, ordered_rows in [('duplicate-id', [a, b, b]), ('order', [b, a, c])]:
            result = run(['index'], stamped(3, pack(3, ordered_rows))+ask)
            require(result == f'{rejection} 0 0\nunknown 0 0\n'.encode(), rejection)
            results[rejection] = 'rejected, no retained slots'
        absent = f'load 81 4 {zlib.crc32(expected[4][:-4])} 0\n'.encode()
        actual = run(['index'], load(3)+absent+load(3)+ask+load(4)+ask)
        require(actual == (b'loaded 3 3\nmissing 3 3\nhead-regression 3 3\n'
                           b'unknown 3 3\nloaded 3 4\nrevoked 3 4\n'), 'no hidden fallback')
        results['unavailable-newer-view'] = 'unknown until explicit restore, then revoked'
        require(run(['index'], b'load 81 4 0 389\n', 3) == b'capacity 0 0\n', 'capacity')
        en = run(['demo']).decode().splitlines()
        zh = run(['demo', '--zh']).decode().splitlines()
        views = [v for v in en if v.startswith('view=')]
        require(len(views) == 6 and views == [v for v in zh if v.startswith('view=')], 'demo')
        require('合成文本' in zh[1], 'translation')
        version = run(['--version']).decode().strip()
        require('1.0.0-preview.1' in version, 'version')
    print(json.dumps(dict(version=version, source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                          frame_bytes=[len(b) for b in images.values()], checks=results,
                          rollback_limit='common rollback of all inputs is undetectable'), indent=2))


if __name__ == '__main__':
    check()
