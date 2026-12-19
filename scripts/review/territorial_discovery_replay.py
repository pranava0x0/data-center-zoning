"""Replay frozen territorial notice/GIS discovery with networking disabled.

This verifies archived source bytes and deterministic extraction, not complete register coverage.
"""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import runpy
import socket

R = Path(__file__).resolve().parents[2]
OUTPUTS = ('data/history/territories/territorial_review.json', 'data/national/territory_history_checks.json')


def main():
    baseline = {name: (R / name).read_bytes() for name in OUTPUTS}
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_connection = socket.create_connection
    original_lookup = socket.getaddrinfo
    def blocked(*args, **kwargs):
        raise RuntimeError('Networking disabled during territorial discovery replay')
    transcript = io.StringIO()
    try:
        socket.socket.connect = socket.socket.connect_ex = socket.create_connection = socket.getaddrinfo = blocked
        with contextlib.redirect_stdout(transcript):
            case = runpy.run_path(str(R / 'scripts/collectors/territories/case_screen.py'))
            case['build']()
            permit = runpy.run_path(str(R / 'scripts/collectors/territories/permit_screen.py'))
            permit['run'](False)
        changed = [name for name, blob in baseline.items() if (R / name).read_bytes() != blob]
        if changed:
            raise ValueError('Frozen discovery outputs changed: ' + ', '.join(changed))
    finally:
        socket.socket.connect = original_connect
        socket.socket.connect_ex = original_connect_ex
        socket.create_connection = original_connection
        socket.getaddrinfo = original_lookup
        # A failed reproduction must not silently replace the reviewed snapshot.
        for name, blob in baseline.items():
            (R / name).write_bytes(blob)
    report = dict(passed=True, networking_disabled=True,
                  outputs={name: hashlib.sha256(blob).hexdigest() for name, blob in baseline.items()},
                  meaning='Byte-verified cache replay of bounded discovery only; not a live refresh, exhaustive research, or a legal absence finding.',
                  transcript=transcript.getvalue().splitlines())
    dest = R / 'output/research/territorial-discovery-replay.json'
    dest.parent.mkdir(exist_ok=True, parents=True)
    dest.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
