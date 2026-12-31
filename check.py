"""Read-only study checks. Python 3.11+, no model or network needed."""
from pathlib import Path
import hashlib
import subprocess
import sys

root = Path(__file__).resolve().parent
if sys.version_info < (3, 11):
    raise SystemExit('Python 3.11 or later is required')
for name, scripts in [
    ('001-inventory', ('test_evidence.py', 'verify.py')),
    ('002-vulkan', ('verify.py',)),
    ('003-visual-actions', ('test_grants.py', 'verify.py')),
]:
    study = root / 'studies' / name
    print(name, flush=True)
    manifest = (study / 'SHA256SUMS').read_text().splitlines()
    expected = {}
    for row in manifest:
        digest, name = row.split('  ', 1)
        if name in expected:
            raise SystemExit('Duplicate entry in manifest')
        expected[name] = digest
    files = {p.relative_to(study).as_posix(): p for p in (study / 'data').rglob('*') if p.is_file()}
    if files.keys() != expected.keys():
        raise SystemExit('The set of archived data files has changed')
    for name, path in files.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected[name]:
            raise SystemExit(f'Archive checksum mismatch in {name}')
    print(f'{len(files)} archived data files match the published checksums.', flush=True)
    for script in scripts:
        subprocess.run([sys.executable, '-B', study / 'src' / script], check=True)
study = root / 'studies/001-inventory'
svg = subprocess.check_output([sys.executable, '-B', study / 'src/chart.py'])
if svg != (study / 'timing.svg').read_bytes():
    raise SystemExit('Chart differs from results.csv')
print('Chart matches the recorded data.')
