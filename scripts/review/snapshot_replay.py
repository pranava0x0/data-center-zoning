"""Rebuild the current snapshot without ignored caches and compare the release archive and standalone viewer.

This validates snapshot packaging, not full source-cache replay or research completeness.
The current working tree is copied, including authorized uncommitted files; Git metadata is not copied.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

R = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    # Git's tracked/standard-untracked inventory deliberately omits ignored evidence caches and _site.
    names = subprocess.check_output(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard'], cwd=R).decode().split('\0')
    temp = Path(tempfile.mkdtemp(prefix='ordinance-snapshot-replay-'))
    root = temp / 'project'
    root.mkdir()
    copied = 0
    inventory = []
    for name in sorted(set(names) - {''}):
        source = R / name
        if not source.exists():
            continue  # a tracked deletion is part of the current working tree
        if not source.is_file() or source.is_symlink():
            raise ValueError('Snapshot requires regular project files: ' + name)
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        copied += 1
        inventory.append(dict(path=name, bytes=target.stat().st_size, sha256=sha(target)))
    if (root / 'cache').exists():
        raise ValueError('Ignored evidence cache unexpectedly copied')
    inventory_file = temp / 'inputs.json'
    inventory_file.write_text(json.dumps(inventory, indent=2) + '\n')
    guard = temp / 'network-guard'
    guard.mkdir()
    (guard / 'sitecustomize.py').write_text('''import socket
def blocked(*args, **kwargs):
    raise RuntimeError("Network access blocked during isolated snapshot replay")
socket.socket.connect = blocked
socket.socket.connect_ex = blocked
socket.create_connection = blocked
socket.getaddrinfo = blocked
''')
    env = dict(os.environ, PYTHONPATH=str(guard))
    log = temp / 'site.log'
    with log.open('w') as stream:
        completed = subprocess.run(['make', 'site'], cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT)
    original = sorted((R / '_site/downloads').glob('atlas-*.zip'))
    replayed = sorted((root / '_site/downloads').glob('atlas-*.zip'))
    hashes = {p.name: sha(p) for p in original}
    replay_hashes = {p.name: sha(p) for p in replayed}
    original_viewer = sha(R / 'viewer/index.html')
    replayed_viewer = sha(root / 'viewer/index.html')
    passed = completed.returncode == 0 and bool(hashes) and hashes == replay_hashes and original_viewer == replayed_viewer
    report = dict(revision=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=R).decode().strip(),
                  working_tree_included=True, copied_files=copied, initial_cache_present=False,
                  input_inventory_sha256=sha(inventory_file), input_inventory=str(inventory_file),
                  python_network_blocked=True, site_exit_code=completed.returncode,
                  original_archives=hashes, replayed_archives=replay_hashes, byte_identical=hashes == replay_hashes,
                  standalone_original_sha256=original_viewer, standalone_replayed_sha256=replayed_viewer,
                  standalone_byte_identical=original_viewer == replayed_viewer,
                  log=str(log), snapshot=str(root), passed=passed)
    (temp / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
