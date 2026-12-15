"""Deterministically validate research-agent intake files before any finding reaches the ordinance tables.

Intake files are JSON Lines under data/ordinance/research_intake/<date>/, one object per target (schema in
docs/research-intake.md). Two passes:

  structure  (always, offline): schema, enums, target ids, quote length and data-center term, status/evidence
             consistency. Same input -> same verdicts, no network.
  quotes     (--fetch or --offline): each candidate rule's quote must occur in the text of its source_url.
             --fetch downloads missing sources into the content-addressed store cache/research-intake/ and pins
             url -> sha256 in <intake dir>/sources.lock.json. --offline reads only pinned bytes, so a later
             re-run gives the same verdicts as the run that wrote the lock.

    python3 scripts/ordinances/validate_research_intake.py data/ordinance/research_intake/2026-12-14
    python3 scripts/ordinances/validate_research_intake.py data/ordinance/research_intake/2026-12-14 --fetch
    python3 scripts/ordinances/validate_research_intake.py data/ordinance/research_intake/2026-12-14 --offline

Writes <intake dir>/validation.json (validation.structure.json without a quote pass) and exits 1 if any row is rejected. Validation never edits the rule tables.
"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # scripts/ on the import path
import argparse, csv, hashlib, json, re, unicodedata
from urllib.parse import urlsplit
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGETS = ROOT / 'data/ordinance/targets.csv'
PENDING = ROOT / 'data/ordinance/pending.json'
REVIEWS = ROOT / 'data/ordinance/target_reviews.json'
STORE = ROOT / 'cache/research-intake'

STATUSES = {'pathway_table', 'partial', 'no_dc_provision_found', 'blocked', 'pending_only', 'no_zoning_authority'}
KINDS = {'definition', 'use_permission', 'standard', 'moratorium', 'other'}
# Evidence strength of a target status. An intake row may not lower a target below its current review: a refusal
# or a skipped re-fetch is not evidence that a reviewed rule or draft went away. Lowering is a reviewer's decision.
RANK = {'pathway_table': 4, 'partial': 3, 'pending_only': 2, 'no_dc_provision_found': 1, 'no_zoning_authority': 1, 'blocked': 0}
PATHS = {'by_right', 'conditional', 'special_use', 'prohibited', 'silent'}
# Same vocabulary as pipeline/scope_audit.py, so a row passing here also passes the build's specificity audit.
DC = re.compile(r'data[\s-]*(?:cent(?:er|re)s?|processing|storage)|datacent|server farms?|hyperscale|'
                r'digital (?:storage|infrastructure|data)|computer (?:storage|processing)|colocation', re.I)
MIN_WORDS, MAX_WORDS = 8, 40
# Commercial code aggregators re-host ordinances without an adoption trail. They can point at a provision, but a
# rule must cite the government's own host or its official code publisher.
MIRRORS = ('zoneomics.com', 'gridics.com', 'zoningpoint.com', 'landvision.com', 'scribd.com')
TOP_KEYS = {'target_id', 'proposed_status', 'reason', 'sources_checked', 'candidate_rules', 'pending', 'researched_at'}
RULE_KEYS = {'source_url', 'quote', 'locator', 'dc_specific', 'rule_kind', 'districts', 'adopted', 'ordinance_no'}


def norm(s):
    """Compare text the way a reader would: NFKC, unified quotes and dashes, case and whitespace folded."""
    s = unicodedata.normalize('NFKC', s)
    s = s.translate(str.maketrans({'‘': "'", '’': "'", '“': '"', '”': '"',
                                   '–': '-', '—': '-', '­': None}))
    s = re.sub(r'-\s+(?=[a-z])', '', s)  # PDF line-break hyphenation
    return ' '.join(s.lower().split())


def iso_date(v):
    if v is None:
        return True
    if not isinstance(v, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', v):
        return False
    try:
        datetime.strptime(v, '%Y-%m-%d')
        return True
    except (TypeError, ValueError):
        return False


def structure(row, targets, pending_geoids=frozenset(), reviewed_pending=frozenset(), current=None):
    """Offline checks for one intake row. Returns (row_errors, [rule_errors per candidate rule])."""
    err = []
    if not isinstance(row, dict):
        return [f'row is not a JSON object: {type(row).__name__}'], []
    missing = TOP_KEYS - row.keys()
    if missing:
        err.append(f'missing keys: {sorted(missing)}')
    tid = row.get('target_id')
    if tid not in targets:
        err.append(f'unknown target_id {tid!r}')
    st = row.get('proposed_status')
    if st not in STATUSES:
        err.append(f'bad proposed_status {st!r}')
    if not str(row.get('reason') or '').strip():
        err.append('empty reason')
    srcs = row.get('sources_checked') or []
    if not srcs:
        err.append('no sources_checked')
    for s in srcs:
        if not isinstance(s, dict) or not str(s.get('url', '')).startswith(('http://', 'https://')):
            err.append(f'bad sources_checked entry {s!r}')
    rules = row.get('candidate_rules') or []
    rule_err = []
    for r in rules:
        e = []
        if not isinstance(r, dict):
            rule_err.append([f'candidate rule is not a JSON object: {r!r}'[:200]])
            continue
        miss = RULE_KEYS - r.keys()
        if miss:
            e.append(f'missing keys: {sorted(miss)}')
        if not str(r.get('source_url', '')).startswith(('http://', 'https://')):
            e.append('source_url is not http(s)')
        host = (urlsplit(str(r.get('source_url', ''))).hostname or '').lower()
        if any(host == m or host.endswith('.' + m) for m in MIRRORS):
            e.append(f'third-party mirror {host}; cite the official host or code publisher')
        q = str(r.get('quote') or '')
        n = len(q.split())
        if not MIN_WORDS <= n <= MAX_WORDS:
            e.append(f'quote has {n} words (need {MIN_WORDS}-{MAX_WORDS})')
        if r.get('dc_specific') and not DC.search(q):
            e.append('dc_specific quote names no data-center term')
        if r.get('rule_kind') not in KINDS:
            e.append(f'bad rule_kind {r.get("rule_kind")!r}')
        for d in r.get('districts') or []:
            if not isinstance(d, dict) or not str(d.get('district') or '').strip() or d.get('path') not in PATHS:
                e.append(f'bad district entry {d!r}')
        if not iso_date(r.get('adopted')):
            e.append(f'adopted is not YYYY-MM-DD: {r.get("adopted")!r}')
        rule_err.append(e)
    dc_rules = [r for r, e in zip(rules, rule_err) if not e and r.get('dc_specific')]
    if st == 'pathway_table' and not any(r.get('districts') for r in dc_rules):
        err.append('pathway_table needs a data-center rule with coded districts')
    if st == 'partial' and not dc_rules:
        err.append('partial needs at least one data-center rule')
    if st == 'no_dc_provision_found' and dc_rules:
        err.append('no_dc_provision_found contradicts its own data-center rules')
    if st == 'pending_only' and not row.get('pending') and targets.get(tid) not in pending_geoids and tid not in reviewed_pending:
        err.append('pending_only needs a pending item (in the row, in pending.json, or a prior pending_only review)')
    was = (current or {}).get(tid)
    if was in RANK and st in RANK and RANK[st] < RANK[was]:
        err.append(f'lowers {was} to {st}; a failed re-fetch is not evidence of change (reviewer decision)')
    for p in row.get('pending') or []:
        if not isinstance(p, dict) or not str(p.get('source_url', '')).startswith(('http://', 'https://')):
            err.append(f'pending item without source_url {p!r}')
    return err, rule_err


def text_of(body):
    if body[:5] == b'%PDF-':
        import fitz
        with fitz.open(stream=body, filetype='pdf') as doc:
            return ' '.join(page.get_text() for page in doc)
    from lib.text import htmltext
    return htmltext(body)


def fetch(url):
    import lib.net as net
    return net.request(url, retries=2, timeout=60).body


def source_bytes(url, lock, mode):
    """Bytes for url from the pinned store; with mode 'fetch', download and pin anything not yet pinned."""
    pinned = lock.get(url)
    if pinned and (STORE / pinned).exists():
        return (STORE / pinned).read_bytes(), pinned, None
    if mode != 'fetch':
        return None, None, 'pinned bytes missing from cache/research-intake (run with --fetch)' if pinned else 'not pinned (run with --fetch)'
    try:
        body = fetch(url)
    except Exception as e:  # report every refusal or HTTP error as a verdict, never retry another way
        return None, None, f'fetch failed: {type(e).__name__}: {str(e)[:120]}'
    sha = hashlib.sha256(body).hexdigest()
    if pinned and sha != pinned:
        # The pinned bytes are gone and the source now serves different ones: never repin silently.
        return None, None, f'pinned bytes missing and source changed ({pinned[:12]} -> {sha[:12]}); re-review before repinning'
    STORE.mkdir(parents=True, exist_ok=True)
    (STORE / sha).write_bytes(body)
    lock[url] = sha
    return body, sha, None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('intake_dir', type=Path)
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--fetch', action='store_true', help='download unpinned sources and pin them')
    g.add_argument('--offline', action='store_true', help='check quotes against pinned sources only')
    a = ap.parse_args(argv)
    mode = 'fetch' if a.fetch else 'offline' if a.offline else None
    with TARGETS.open() as f:
        targets = {r['target_id']: r['geoid'] for r in csv.DictReader(f)}
    pending_geoids = frozenset(p.get('geoid') for p in json.loads(PENDING.read_text()))
    current = {r['target_id']: r.get('status') for r in json.loads(REVIEWS.read_text())}
    reviewed_pending = frozenset(t for t, st in current.items() if st == 'pending_only')
    lock_path = a.intake_dir / 'sources.lock.json'
    lock = json.loads(lock_path.read_text()) if lock_path.exists() else {}
    texts, results = {}, []
    seen = {}
    for f in sorted(a.intake_dir.glob('agent-*.jsonl')):
        for ln, line in enumerate(f.read_text().splitlines(), 1):
            if not line.strip():
                continue
            where = f'{f.name}:{ln}'
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                results.append({'where': where, 'target_id': None, 'verdict': 'rejected', 'errors': [f'bad JSON: {e}'], 'rules': []})
                continue
            err, rule_err = structure(row, targets, pending_geoids, reviewed_pending, current)
            if not isinstance(row, dict):
                results.append({'where': where, 'target_id': None, 'verdict': 'rejected', 'errors': err, 'rules': []})
                continue
            tid = row.get('target_id')
            if tid in seen:
                err.append(f'duplicate target_id (also {seen[tid]})')
            seen[tid] = where
            rules = []
            for r, e in zip(row.get('candidate_rules') or [], rule_err):
                v = {'source_url': r.get('source_url') if isinstance(r, dict) else None,
                     'locator': r.get('locator') if isinstance(r, dict) else None, 'errors': list(e)}
                if mode and not e:
                    url = r['source_url']
                    if url not in texts:
                        body, sha, why = source_bytes(url, lock, mode)
                        texts[url] = (norm(text_of(body)) if body else None, sha, why)
                    txt, sha, why = texts[url]
                    v['sha256'] = sha
                    if why:
                        v['errors'].append(why)
                    elif norm(r['quote']) not in txt:
                        v['errors'].append('quote not found in source text')
                    else:
                        v['quote_matched'] = True
                rules.append(v)
            bad_rules = sum(bool(v['errors']) for v in rules)
            verdict = 'rejected' if err else 'rules_rejected' if bad_rules else 'accepted' if mode or not rules else 'structure_ok'
            results.append({'where': where, 'target_id': tid, 'proposed_status': row.get('proposed_status'),
                            'verdict': verdict, 'errors': err, 'rules': rules})
    if mode == 'fetch':
        lock_path.write_text(json.dumps(dict(sorted(lock.items())), indent=1) + '\n')
    summary = {}
    for r in results:
        summary[r['verdict']] = summary.get(r['verdict'], 0) + 1
    out = {'intake_dir': a.intake_dir.name,
           'quote_check': mode or 'skipped', 'summary': dict(sorted(summary.items())), 'rows': results}
    # A structure-only run must not overwrite the quote verdicts a --fetch/--offline run recorded.
    (a.intake_dir / ('validation.json' if mode else 'validation.structure.json')).write_text(json.dumps(out, indent=1) + '\n')
    for r in results:
        flag = '' if r['verdict'] in ('accepted', 'structure_ok') else '  <-- ' + '; '.join(
            r['errors'] + [f"rule {v.get('locator')}: {'; '.join(v['errors'])}" for v in r['rules'] if v['errors']])
        print(f"{r['where']:16} {str(r['target_id']):28} {str(r.get('proposed_status')):22} {r['verdict']}{flag}")
    print(json.dumps(out['summary']))
    return 1 if any(r['verdict'] in ('rejected', 'rules_rejected') for r in results) else 0


if __name__ == '__main__':
    sys.exit(main())
