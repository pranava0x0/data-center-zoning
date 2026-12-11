"""Ledger of independent checks on telecom rows and matrix answers: who checked what, when, and the verdict.

    python3 scripts/pipeline/telecom_validation_ledger.py status
    python3 scripts/pipeline/telecom_validation_ledger.py batches --out DIR [--size 45]     # every unchecked entry
    python3 scripts/pipeline/telecom_validation_ledger.py record VERDICTS.json --checker "Model or person" [--date YYYY-MM-DD]

data/telecom/validation.json maps an entry (a provision id, or "ST dimension" for a none_found or blocked cell) to its
checks, newest last: {"date", "checker", "verdict", "note", "applied", "sha"}. `sha` fingerprints the row or answer as it stood when
the check was recorded; an entry counts as checked only while its newest check's fingerprint matches, so any later edit
puts it back in the queue. Record a check after applying its corrections, so the fingerprint is of the corrected entry. `batches` writes DIR/batch-N.md for
checkers (same format as telecom_validation_sample.py) and DIR/batches.json. `record` reads the checker's verdict file, a
JSON array of {"entry", "verdict": CONFIRMED|CHANGE|REMOVE, "reason", "changes", "applied"}. Apply CHANGE and REMOVE
verdicts first, through telecom_intake.py or a reviewed data edit, and set `applied` to what was done; a CHANGE or REMOVE
without `applied` is recorded but leaves the entry in the queue.
"""
import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.telecom_state_scope import R, load, matrix
from pipeline.telecom_validation_sample import render

LEDGER = R / 'data/telecom/validation.json'
VERDICTS = ('CONFIRMED', 'CHANGE', 'REMOVE')


def read():
    return json.loads(LEDGER.read_text()) if LEDGER.exists() else {}


def entries(registry, provisions):
    """Every checkable entry with its key: published or held provisions, and none_found / blocked cells."""
    cells, _ = matrix(registry, provisions)
    rows = [(p['id'], p) for p in provisions]
    answers = [(f"{c['state']} {c['dimension']}", c) for c in cells if c['status'] in ('none_found', 'blocked')]
    return rows, answers


FIELDS = ('state', 'jurisdiction', 'jurisdiction_type', 'geoid', 'issuer', 'title', 'brief', 'summary', 'locator', 'evidence',
          'source_id', 'page', 'state_dimension', 'scope_class', 'scope_basis', 'document_status', 'publication_status',
          'hold_reason', 'status_reported', 'effective', 'category', 'record_type')


SOURCE_FIELDS = ('url', 'title', 'text_sha256')


def fingerprint(obj, source=None):
    """Hash of what a checker judges: a provision's claim fields and its cited source (URL, title and archived-text
    receipt, so a corrected or refreshed source re-queues every row citing it), or an answer's status and searched entries."""
    if 'searched' in obj:
        body = dict(status=obj['status'], searched=obj['searched'])
    else:
        body = {k: obj.get(k) for k in FIELDS}
        if source:
            body['source'] = {k: source.get(k) for k in SOURCE_FIELDS}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def checked(ledger, key, obj, source=None):
    """Current when the newest check saw the entry as it is now, and either confirmed it or had its corrections applied."""
    checks = ledger.get(key)
    if not checks or checks[-1].get('sha') != fingerprint(obj, source):
        return False
    return checks[-1]['verdict'] == 'CONFIRMED' or bool(checks[-1].get('applied'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('status')
    b = sub.add_parser('batches')
    b.add_argument('--out', type=Path, required=True)
    b.add_argument('--size', type=int, default=45)
    r = sub.add_parser('record')
    r.add_argument('verdicts', type=Path)
    r.add_argument('--checker', required=True)
    r.add_argument('--date', default=date.today().isoformat())
    a = ap.parse_args()
    registry, provisions, sources = load()
    ledger = read()
    rows, answers = entries(registry, provisions)
    todo_rows = [p for k, p in rows if not checked(ledger, k, p, sources.get(p['source_id']))]
    todo_answers = [c for k, c in answers if not checked(ledger, k, c)]
    if a.cmd == 'status':
        print(f'{len(rows) - len(todo_rows)}/{len(rows)} provisions and {len(answers) - len(todo_answers)}/{len(answers)} '
              f'no-match or blocked answers have a current independent check.')
        return
    if a.cmd == 'batches':
        a.out.mkdir(parents=True, exist_ok=True)
        # Keep a source's rows together so a checker reads each document once.
        todo_rows.sort(key=lambda p: (p['state'], p['source_id'], p['id']))
        items = [('row', p) for p in todo_rows] + [('answer', c) for c in todo_answers]
        plan = []
        for i in range(0, len(items), a.size):
            chunk = items[i:i + a.size]
            n = i // a.size + 1
            pick = [x for t, x in chunk if t == 'row']
            chosen = [x for t, x in chunk if t == 'answer']
            (a.out / f'batch-{n}.md').write_text('\n'.join(render(f'# Telecom validation batch {n}', pick, chosen, sources)))
            plan.append(dict(batch=n, rows=[p['id'] for p in pick], answers=[f"{c['state']} {c['dimension']}" for c in chosen]))
        (a.out / 'batches.json').write_text(json.dumps(plan, indent=1) + '\n')
        print(f'{len(todo_rows)} provisions and {len(todo_answers)} answers in {len(plan)} batches -> {a.out}')
        return
    objs = dict(rows) | dict(answers)
    verdicts = json.loads(a.verdicts.read_text())
    # An entry may be gone once its verdict is applied (a removed row, an answer that became a provision): such verdicts
    # are kept as history, and need `applied` to say what happened.
    bad = [v.get('entry') for v in verdicts if v.get('verdict') not in VERDICTS
           or (v.get('entry') not in objs and not (v['verdict'] != 'CONFIRMED' and v.get('applied')))]
    if bad:
        sys.exit('unknown entry, unknown verdict, or a gone entry without `applied`: ' + ', '.join(map(str, bad[:10])))
    for v in verdicts:
        check = dict(date=a.date, checker=a.checker, verdict=v['verdict'], note=v.get('reason', '')[:400])
        if v['verdict'] != 'CONFIRMED' and v.get('applied'):
            check['applied'] = v['applied'][:200]
        if v['entry'] in objs:
            check['sha'] = fingerprint(objs[v['entry']], sources.get(objs[v['entry']].get('source_id')))
        ledger.setdefault(v['entry'], []).append(check)
    LEDGER.write_text(json.dumps(dict(sorted(ledger.items())), indent=1, ensure_ascii=False) + '\n')
    print(f'recorded {len(verdicts)} checks by {a.checker} on {a.date}')


if __name__ == '__main__':
    main()
