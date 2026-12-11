"""Apply a reviewed validator verdict file to the telecom collection, then mark what was applied.

    python3 scripts/pipeline/telecom_apply_verdicts.py VERDICTS.json            # dry run: print what would change
    python3 scripts/pipeline/telecom_apply_verdicts.py VERDICTS.json --apply    # edit provisions/sources, write VERDICTS.applied.json

A reviewer reads the checker's verdicts first and sets "skip": "<reason>" on any CHANGE or REMOVE they reject (the verdict
is then recorded as reviewed but not applied). For provisions, CHANGE sets the given fields (`source_title` renames the
source); REMOVE deletes the row, and its source and archived text when no other row cites them. Changes to no-match or
blocked answers are not applied here: resubmit them through scripts/collectors/telecom_intake.py with "replaces": true.
Fields the build derives, and `id` and `evidence`, are refused: a new quote needs intake so it is checked against the text.
Afterwards record the applied file in the ledger:

    python3 scripts/pipeline/telecom_validation_ledger.py record VERDICTS.applied.json --checker NAME
"""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.telecom_state_scope import R

D = R / 'data/telecom'
EDITABLE = {'title', 'brief', 'summary', 'locator', 'category', 'scope_class', 'scope_basis', 'status_reported', 'document_status',
            'record_type', 'effective', 'page', 'issuer', 'jurisdiction', 'geoid', 'hold_reason', 'publication_status',
            'state_dimension', 'source_title'}


def plan(verdicts, provisions, sources):
    """(edits, removals, left) without touching anything: edits are (row, field, old, new)."""
    rows = {p['id']: p for p in provisions}
    edits, removals, left = [], [], []
    for v in verdicts:
        if v['verdict'] == 'CONFIRMED' or v.get('skip'):
            continue
        p = rows.get(v['entry'])
        if p is None:
            left.append((v['entry'], 'not a provision: apply through intake with "replaces": true'))
        elif v['verdict'] == 'REMOVE':
            removals.append(p)
        else:
            bad = sorted(set(v.get('changes', {})) - EDITABLE)
            if bad or not v.get('changes'):
                left.append((v['entry'], 'fields not editable here: ' + ', '.join(bad) if bad else 'CHANGE without changes'))
                continue
            shared = sum(q['source_id'] == p['source_id'] for q in provisions) > 1
            if 'source_title' in v['changes'] and shared:
                left.append((v['entry'], 'source_title of a source other rows also cite: retitle it by hand to cover them all'))
                continue
            for k, new in v['changes'].items():
                old = (sources.get(p['source_id']) or {}).get('title') if k == 'source_title' else p.get(k)
                if old != new:
                    edits.append((p, k, old, new))
    return edits, removals, left


def referenced_elsewhere():
    """Every string in the other telecom data files (coverage, instruments, ...), so a source they cite is never
    deleted with the last provision that cited it."""
    seen = set()

    def walk(x):
        if isinstance(x, str):
            seen.add(x)
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for f in sorted(D.glob('*.json')):
        if f.name not in ('provisions.json', 'sources.json', 'validation.json'):
            walk(json.loads(f.read_text()))
    return seen


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('verdicts', type=Path)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    verdicts = json.loads(a.verdicts.read_text())
    provisions = json.loads((D / 'provisions.json').read_text())
    sources = json.loads((D / 'sources.json').read_text())
    edits, removals, left = plan(verdicts, provisions, sources)
    for p, k, old, new in edits:
        print(f"CHANGE {p['id']}.{k}: {str(old)[:90]!r} -> {str(new)[:90]!r}")
    for p in removals:
        print(f"REMOVE {p['id']}")
    for entry, why in left:
        print(f'LEFT   {entry}: {why}')
    if not a.apply:
        print(f'Dry run: {len(edits)} field edits, {len(removals)} removals, {len(left)} left for intake or review.')
        return
    for p, k, old, new in edits:
        if k == 'source_title':
            sources[p['source_id']]['title'] = new
        elif new is None:
            p.pop(k, None)
        else:
            p[k] = new
    gone = {p['id'] for p in removals}
    provisions = [p for p in provisions if p['id'] not in gone]
    cited = {p['source_id'] for p in provisions} | referenced_elsewhere()
    for p in removals:
        s = p['source_id']
        if s not in cited and s in sources:
            text = sources.pop(s).get('text_path')
            if text and (R / text).exists():
                (R / text).unlink()
    (D / 'provisions.json').write_text(json.dumps(provisions, indent=2, ensure_ascii=False) + '\n')
    (D / 'sources.json').write_text(json.dumps(sources, indent=2, ensure_ascii=False) + '\n')
    done = {v['entry'] for v in verdicts if v['verdict'] == 'CHANGE' and not v.get('skip')} - {e for e, _ in left} | gone
    for v in verdicts:
        if v['entry'] in done:
            v['applied'] = 'removed' if v['entry'] in gone else 'fields set: ' + ', '.join(sorted(v['changes']))
    out = a.verdicts.with_suffix('.applied.json')
    out.write_text(json.dumps(verdicts, indent=1, ensure_ascii=False) + '\n')
    print(f'Applied {len(edits)} field edits and {len(removals)} removals; {len(left)} left. Record {out} in the ledger.')


if __name__ == '__main__':
    main()
