"""Restore an evidence bundle into a fresh temporary cache and verify its complete inventory.

Uses the project's actual restore implementation; never overwrites the workspace cache.
The temporary restored files are removed after verification. The input bundle is retained.
"""
import argparse
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile

R = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(R/'scripts'))
from pipeline import cache_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bundle', type=Path)
    parser.add_argument('--out', type=Path, default=R/'output/research/cache-bundle.json')
    args = parser.parse_args()
    bundle = args.bundle.resolve()
    transcript = io.StringIO()
    with tempfile.TemporaryDirectory(prefix='ordinance-cache-restore-') as temp:
        cache_bundle.CACHE = Path(temp)/'cache'
        cache_bundle.CACHE.mkdir()
        cache_bundle.INV = cache_bundle.CACHE/'INVENTORY.tsv'
        with contextlib.redirect_stdout(transcript):
            try:
                cache_bundle.restore(bundle)
            except SystemExit as result:
                if result.code != 0:
                    raise
        lines = cache_bundle.INV.read_text().splitlines()
        inventory_hash = cache_bundle.sha(cache_bundle.INV)
        original_bytes = sum(int(line.split('\t')[1]) for line in lines[1:])
    try:
        name = str(bundle.relative_to(R))
    except ValueError:
        name = str(bundle)
    report = dict(bundle=name, bundle_sha256=cache_bundle.sha(bundle), bundle_bytes=bundle.stat().st_size,
                  inventory_sha256=inventory_hash, restored_files=len(lines)-1, restored_source_bytes=original_bytes,
                  fresh_temporary_cache=True, workspace_cache_overwritten=False, temporary_restore_removed=True,
                  inventory_sizes_and_hashes_verified=True, passed=True, transcript=transcript.getvalue().splitlines(),
                  meaning='Complete bundle inventory roundtrip through the existing restore implementation; not research completeness or independent source interpretation.')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
