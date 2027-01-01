# SPDX-License-Identifier: MIT
"""Package the explicit source lesson. No network, secrets, installation or runtime changes."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.0.0-preview.1'
NAME = 'rove-result-history-' + VERSION + '.zip'
FILES = ('README.md', 'rove_history.cpp', 'check.py')


def content(rel):
    p = ROOT / rel
    if not p.is_file() or p.resolve() != p:
        raise ValueError('missing or redirected source')
    raw = p.read_bytes()
    if not 0 < len(raw) <= 100000 or b'\r' in raw:
        raise ValueError('expected bounded LF text')
    raw.decode('utf8')
    return raw


def build():
    payload = {n:content('examples/result_history/'+n) for n in FILES}
    for data in payload.values():
        if VERSION.encode() not in data:
            raise ValueError('version mismatch')
    payload['LICENSE.txt'] = content('LICENSE')
    payload['NOTICE.txt'] = (
        'Rove Result History '+VERSION+'\nCopyright (c) 2026-2027 TechABJ. Contact zeruik@qq.com.\n'
        'MIT. Unsigned offline source example. AI-assisted development.\n'
        'C++17 compiler and optional Python interpreter are external prerequisites.\n'
        'No bundled third-party libraries, drivers, ROS nodes or runtime installer.\n').encode()
    component = dict(type='application',name='rove-result-history',version=VERSION,author='TechABJ',
                     licenses=[dict(license=dict(id='MIT'))])
    sbom = dict(bomFormat='CycloneDX',specVersion='1.5',version=1,metadata=dict(component=component),
                components=[dict(type='file',name=n,hashes=[dict(alg='SHA-256',content=sha256(d).hexdigest())])
                            for n,d in sorted(payload.items())])
    payload['SBOM.cdx.json'] = (json.dumps(sbom,indent=2)+'\n').encode()
    payload['SHA256SUMS.txt'] = ''.join(f'{sha256(d).hexdigest()}  {n}\n'
                                        for n,d in sorted(payload.items())).encode()
    buf = BytesIO()
    with ZipFile(buf,'w') as z:
        for n,d in sorted(payload.items()):
            entry = ZipInfo(n)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            z.writestr(entry,d)
    return buf.getvalue()


def main():
    if sys.argv[1:] not in ([],['--check']):
        raise SystemExit('expected no arguments or --check')
    data = build()
    print(sha256(data).hexdigest(),NAME,flush=True)
    if sys.argv[1:]:
        expected = json.loads(content('evidence/result-history.json'))
        if len(data) != expected['package_bytes'] or sha256(data).hexdigest() != expected['package_sha256']:
            raise ValueError('different package')
        existing = ROOT / 'build' / NAME
        if existing.resolve() != existing or (existing.exists() and
                (not existing.is_file() or existing.stat().st_size != len(data) or existing.read_bytes() != data)):
            raise ValueError('existing ZIP does not match')
        with TemporaryDirectory(prefix='Rove lesson ') as stage, ZipFile(BytesIO(data)) as z:
            for n in FILES:
                with (Path(stage)/n).open('xb') as f:
                    f.write(z.read(n))
            out = subprocess.check_output([sys.executable,'-I','-B','-S','check.py'],cwd=stage,timeout=150)
            if json.loads(out) != expected['result']:
                raise ValueError('different behavior')
            print('Verified packaged CLI and independent reference, including known rollback limitation.')
    else:
        output = ROOT / 'build'
        if output.resolve()!=output:
            raise ValueError('redirected build directory')
        output.mkdir(exist_ok=True)
        with (output/NAME).open('xb') as f:
            f.write(data)


if __name__=='__main__':
    main()
