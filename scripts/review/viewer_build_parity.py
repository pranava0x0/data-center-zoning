"""Compare full-cache and snapshot viewer builds byte-for-byte with Python networking blocked."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

R = Path(__file__).resolve().parents[2]


def main():
    target = R/'viewer/index.html'
    baseline = target.read_bytes()
    with tempfile.TemporaryDirectory(prefix='ordinance-viewer-parity-') as temp:
        guard = Path(temp)
        (guard/'sitecustomize.py').write_text('''import socket
def blocked(*args, **kwargs):
    raise RuntimeError("Python networking blocked during viewer build comparison")
socket.socket.connect = socket.socket.connect_ex = socket.create_connection = socket.getaddrinfo = blocked
''')
        env = dict(os.environ, PYTHONPATH=str(guard))
        results = {}
        try:
            for name, flags in [('full_cache', []), ('snapshot', ['--snapshot-geography'])]:
                run = subprocess.run([sys.executable, 'scripts/pipeline/build_viewer.py', *flags],
                                     cwd=R, env=env, capture_output=True, text=True, check=True)
                blob = target.read_bytes()
                results[name] = dict(bytes=len(blob), sha256=hashlib.sha256(blob).hexdigest(),
                                     stdout=run.stdout.strip())
            passed = results['full_cache']['sha256'] == results['snapshot']['sha256']
            if not passed:
                raise ValueError('Full-cache and snapshot standalone viewers differ')
        except BaseException:
            target.write_bytes(baseline)
            raise
    report = dict(passed=True, byte_identical=True, python_network_blocked=True, builds=results,
                  meaning='Current evidence labels and frozen display polygons produce identical standalone HTML in both modes; not a research-completeness check.')
    dest = R/'output/research/viewer-build-parity.json'
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
