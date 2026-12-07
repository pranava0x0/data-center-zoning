"""Review sheet for one research batch, for the person or model adjudicating it before `--apply`.

    python3 scripts/pipeline/telecom_batch_review.py FINDINGS.json [--report REPORT.json] [--plan plan.json --batch N] [--out review.md]

Reads the findings, the intake dry-run report (scripts/collectors/telecom_intake.py --report) and, optionally, the batch
plan from scripts/pipeline/telecom_research_plan.py. Offline. Lists, in order of how much each needs a human:

  1. planned cells the batch left unresolved;
  2. items intake rejected, with reasons;
  3. items to read closely: none_found / blocked results that lean on search leads or secondary reports, sources on
     hosts that are not plainly official, quotes or sources already in the collection, and cells resolved two ways;
  4. every accepted cell, one line each, so the reviewer can sample them.

Exit status 1 when a planned cell is unresolved or an item was rejected; 0 otherwise.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.telecom_state_scope import load

OFFICIAL = re.compile(r'(\.gov|\.us|\.mil)$|(^|\.)[a-z]*dot\.org$|(^|\.)(cityof|townof|villageof)[a-z-]+\.(org|com|net)$|(^|\.)(state\.[a-z]{2}\.us|legislature\.[a-z.]+|legis\.[a-z.]+|capitol\.[a-z.]+|'
                      r'nmonesource\.com|tnsosfiles\.com|azleg\.gov|ilga\.gov|njleg\.gov|malegislature\.gov|lrc\.ky\.gov|'
                      r'mgaleg\.maryland\.gov|revisor\.mn\.gov|codes\.ohio\.gov|law\.lis\.virginia\.gov|oregonlegislature\.gov|'
                      r'akleg\.gov|flsenate\.gov|leg\.state\.fl\.us|cga\.ct\.gov|delcode\.delaware\.gov|nysenate\.gov|'
                      r'scstatehouse\.gov|sdlegislature\.gov|le\.utah\.gov|wvlegislature\.gov|wyoleg\.gov|ncleg\.gov|'
                      r'kslegislature\.gov|legislature\.idaho\.gov|leg\.mt\.gov|nebraskalegislature\.gov|leg\.state\.nv\.us|'
                      r'gencourt\.state\.nh\.us|oscn\.net|rilegislature\.gov|vermont\.gov|legislature\.vermont\.gov|app\.leg\.wa\.gov|'
                      r'docs\.legis\.wisconsin\.gov|iga\.in\.gov|legis\.iowa\.gov|revisor\.mo\.gov|arkleg\.state\.ar\.us|'
                      r'alison\.legislature\.state\.al\.us)$', re.I)
LEADS = re.compile(r'search (lead|result|snippet)|secondary|reportedly|news|law[- ]firm|according to|unconfirmed|could not confirm|'
                   r'appears to|research reported|lead only', re.I)


def norm(text):
    return ' '.join((text or '').split()).lower()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('findings', type=Path)
    ap.add_argument('--report', type=Path, help='intake dry-run report; without it every item is treated as not yet checked')
    ap.add_argument('--plan', type=Path)
    ap.add_argument('--batch', type=int)
    ap.add_argument('--out', type=Path, help='write the review as markdown here as well as printing it')
    a = ap.parse_args()
    items = json.loads(a.findings.read_text())
    outcomes = {}
    if a.report and not a.report.exists():
        print(f'No dry-run report at {a.report}; run telecom_intake.py with --report first.', file=sys.stderr)
        sys.exit(1)
    if a.report:
        for r in json.loads(a.report.read_text()):
            m = re.match(r'#(\d+) ', r['item'])
            if m:
                outcomes[int(m[1])] = r
    registry, provisions, sources = load()
    have_quote = {norm(p.get('evidence')): p['id'] for p in provisions}
    have_url = {s['url']: k for k, s in sources.items() if s}
    by_cell = defaultdict(list)
    rejected, close = [], []
    for i, it in enumerate(items):
        r = outcomes.get(i)
        outcome = r['outcome'] if r else ('unchecked' if a.report is None else 'missing from report')
        label = f"#{i} {it.get('state')} {it.get('dimension') or it.get('jurisdiction', '')}"
        if outcome in ('rejected', 'missing from report'):
            rejected.append(f"- {label}: {'; '.join(r['reasons']) if r else 'not in the dry-run report; rerun intake'}")
            continue
        if it.get('dimension') and it.get('state'):
            by_cell[(it['state'], it['dimension'])].append((outcome, it))
        host = urlparse(it.get('url', '')).netloc
        if not OFFICIAL.search(host):
            close.append(f'- {label}: host `{host}` is not plainly official; confirm it is the government publisher')
        if it.get('kind') in ('none_found', 'blocked') and LEADS.search(it.get('result', '')):
            close.append(f"- {label} ({it['kind']}): result leans on leads: \"{it['result'][:160]}\"")
        if it.get('kind') == 'provision' and norm(it.get('quote')) in have_quote:
            close.append(f"- {label}: quote already in the collection as `{have_quote[norm(it.get('quote'))]}`")
        elif it.get('kind') == 'provision' and it.get('url') in have_url:
            close.append(f"- {label}: source already archived as `{have_url[it['url']]}`; check it is not a duplicate row")
        if outcome == 'blocked' and it.get('kind') == 'provision':
            close.append(f'- {label}: provision fetch was refused, so it lands as a blocked cell; the reported rule is unverified')
    for cell, got in by_cell.items():
        kinds = {o for o, _ in got}
        if 'accepted' in kinds and kinds & {'none_found', 'blocked'}:
            close.append(f'- {cell[0]} {cell[1]}: resolved both as a provision and as {sorted(kinds - {"accepted"})}; the provision wins')
    unresolved = []
    if a.plan:
        plan = json.loads(a.plan.read_text())
        planned = [tuple(c) for p in plan if a.batch in (None, p['batch']) for c in p['cells']]
        unresolved = [f'- {st} {dim}' for st, dim in planned if (st, dim) not in by_cell]
    lines = [f'# Batch review: {a.findings.name}', '',
             f"{len(items)} items; {sum(len(v) for v in by_cell.values())} resolve {len(by_cell)} cells; {len(rejected)} rejected or missing.", '']
    for title, rows in (('Unresolved planned cells', unresolved), ('Rejected', rejected), ('Read closely', close)):
        lines += [f'## {title} ({len(rows)})', ''] + (rows or ['- none']) + ['']
    lines += ['## Resolved cells', '']
    for (st, dim), got in sorted(by_cell.items()):
        for outcome, it in got:
            text = it.get('brief') if it.get('kind') == 'provision' else it.get('result', '')
            lines.append(f"- {st} {dim} [{outcome}] {(text or '')[:140]} ({it.get('url')})")
    text = '\n'.join(lines) + '\n'
    if a.out:
        a.out.write_text(text)
    print(text)
    sys.exit(1 if unresolved or rejected else 0)


if __name__ == '__main__':
    main()
