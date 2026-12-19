"""Check the published ordinance evidence before a research rebuild can change outputs."""
import csv
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import quote, urldefrag

R = Path(__file__).resolve().parents[2]


def check(root=R):
    rules = json.loads((root / 'output/rules.json').read_text())
    index = json.loads((root / 'output/source_index.json').read_text())
    actions = root / 'output/ordinance/moratorium_actions.csv'
    if actions.exists():
        with actions.open(newline='') as f:
            rules += [dict(id=x['measure_id'] + ':' + x['sequence'], url=x['url'],
                           sha256=x['source_sha256'], check='snapshot_match')
                      for x in csv.DictReader(f) if x['check'] == 'source_match']
    failures = []
    checked = {}
    for row in rules:
        if row['check'] not in ('snapshot_match', 'visual_source_check'):
            continue
        address = quote(urldefrag(row['url'].strip())[0], safe=":/?&=;%$+@,!~*'()[]-._")
        source = index.get(address, {})
        sha = row.get('sha256')
        for suffix, expected in (('.bin', sha), ('.txt', source.get('text_sha256'))):
            key = (sha, suffix, expected)
            if key not in checked:
                path = root / 'cache/sources' / ((sha or 'unknown') + suffix)
                checked[key] = ('missing' if not path.is_file() else
                                'hash mismatch' if hashlib.sha256(path.read_bytes()).hexdigest() != expected else None)
            if checked[key]:
                failures.append(dict(rule_id=row['id'], source_url=row['url'],
                                     file=(sha or 'unknown') + suffix, problem=checked[key]))
    return failures


def main():
    failures = check()
    if failures:
        print(f'Research cache incomplete: {len({r["rule_id"] for r in failures})} reviewed evidence records, '
              f'{len({r["file"] for r in failures})} missing or changed files.', file=sys.stderr)
        print('Restore the pinned cache with make cache-restore BUNDLE=… before make verify. '
              'Use make site to build and validate committed snapshots. No outputs were changed.', file=sys.stderr)
        for row in failures[:8]:
            print(f'  {row["rule_id"]}: {row["problem"]} {row["file"]}', file=sys.stderr)
        return 1
    print('Published ordinance and verified moratorium evidence cache is intact.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
