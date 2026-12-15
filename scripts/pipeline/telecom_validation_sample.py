"""Draw a reproducible validation sample of telecom rows and matrix answers for an independent checker.

    python3 scripts/pipeline/telecom_validation_sample.py --out sample.md                      # 20 rows, 10 answers, seed 1
    python3 scripts/pipeline/telecom_validation_sample.py --out sample.md --since HEAD~2 --rows 30 --flag KY:small_wireless

Rows added since --since (a git ref) are sampled first; --flag STATE:DIMENSION always includes that cell. Each entry
gives what was claimed (quote, summary, URL, archived text path), so the checker can compare it with the archived text
and the live official source. The checker writes one verdict per entry (CONFIRMED, CHANGE with the correction, or
REMOVE with the reason); a reviewer applies them through scripts/collectors/telecom_intake.py or by editing the data.
Offline: reads committed and working-tree data only.
"""
import argparse
import json
import random
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.telecom_state_scope import R, load, matrix


def ids_at(ref):
    """Provision ids committed at ref; none when the collection did not exist yet. A ref git cannot resolve is an error."""
    if subprocess.run(['git', 'rev-parse', '--verify', '--quiet', f'{ref}^{{commit}}'], capture_output=True, cwd=R).returncode:
        sys.exit(f'unknown git ref: {ref}')
    if subprocess.run(['git', 'cat-file', '-e', f'{ref}:data/telecom/provisions.json'], capture_output=True, cwd=R).returncode:
        return set()
    out = subprocess.run(['git', 'show', f'{ref}:data/telecom/provisions.json'], capture_output=True, text=True, cwd=R)
    if out.returncode:
        sys.exit(f'cannot read provisions.json at {ref}: {out.stderr.strip()}')
    return {p['id'] for p in json.loads(out.stdout)}


INSTRUCTIONS = ('For each entry: read the archived text (path given) and the live official source; check the quote is verbatim and current, '
                'that the summary and brief claim nothing the source does not say, that the dimension and scope are right, and that the law '
                'is still in force. Verdict per entry: CONFIRMED, CHANGE (exact correction) or REMOVE (reason).')


def render(title, pick, chosen, sources):
    """Markdown for a checker: each provision with its claim and source, then each no-match or blocked answer."""
    lines = [title, '', INSTRUCTIONS, '', f'## Provisions ({len(pick)})', '']
    for p in pick:
        s = sources.get(p['source_id'], {})
        lines += [f"### {p['id']}", f"- {p['state']} `{p.get('state_dimension') or 'local'}` · {p['jurisdiction']} · {p['record_type']} / {p['document_status']} · {p['scope_class']}",
                  f"- Source: {s.get('title')} — {s.get('url')} (archived text: `{s.get('text_path')}`; locator {p.get('locator')}{', page ' + str(p['page']) if p.get('page') else ''})",
                  f"- Quote: \"{p['evidence']}\"", f"- Title: {p['title']}", f"- Brief: {p['brief']}", f"- Summary: {p['summary']}",
                  f"- Status reported: {p.get('status_reported')}{'; effective ' + p['effective'] if p.get('effective') else ''}", '']
    lines += [f'## No-match and blocked answers ({len(chosen)})', '']
    for c in chosen:
        lines.append(f"### {c['state']} {c['dimension']} ({c['status']})")
        lines += [f"- {s['source_title']} — {s['url']} (checked {s['date']}): {s['result']}" for s in c['searched']] + ['']
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--rows', type=int, default=20, help='published state rows to sample')
    ap.add_argument('--answers', type=int, default=10, help='none_found / blocked cells to sample')
    ap.add_argument('--since', help='git ref; rows added after it are sampled first')
    ap.add_argument('--flag', action='append', default=[], help='STATE:DIMENSION to include regardless of sampling')
    ap.add_argument('--seed', type=int, default=1)
    a = ap.parse_args()
    rng = random.Random(a.seed)
    registry, provisions, sources = load()
    flags = {tuple(f.split(':', 1)) for f in a.flag}
    rows = [p for p in provisions if p['jurisdiction_type'] == 'state' and p['publication_status'] == 'published']
    new = set(ids_at(a.since)) if a.since else None
    fresh = [p for p in rows if new is not None and p['id'] not in new]
    old = [p for p in rows if p not in fresh]
    flagged = [p for p in rows if (p['state'], p['state_dimension']) in flags]
    # Flagged rows are extra; --rows counts the random draw, new rows first.
    pool = [p for p in fresh if p not in flagged]
    drawn = rng.sample(pool, min(a.rows, len(pool)))
    rest = [p for p in old if p not in flagged]
    drawn += rng.sample(rest, min(a.rows - len(drawn), len(rest)))
    pick = flagged + drawn
    cells, _ = matrix(registry, provisions)
    answers = [c for c in cells if c['status'] in ('none_found', 'blocked')]
    chosen = [c for c in answers if (c['state'], c['dimension']) in flags]
    chosen += rng.sample([c for c in answers if c not in chosen], max(0, min(a.answers, len(answers) - len(chosen))))
    title = f'# Telecom validation sample (seed {a.seed}{", since " + a.since if a.since else ""})'
    lines = render(title, pick, chosen, sources)
    a.out.write_text('\n'.join(lines))
    print(f'{len(pick)} provisions ({len([p for p in pick if p in fresh])} new), {len(chosen)} answers -> {a.out}')


if __name__ == '__main__':
    main()
