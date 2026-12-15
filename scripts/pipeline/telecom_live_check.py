"""Re-fetch the official sources behind telecom rows and check each quote is still in the live text.

    python3 scripts/pipeline/telecom_live_check.py --out DIR                  # every source a provision cites
    python3 scripts/pipeline/telecom_live_check.py --out DIR --state OH --limit 5

The build already proves each quote is in the archived text. This checks currency: whether the publisher still serves
the quoted words. Fetches go through lib/net.py, so robots.txt and crawl delays are honored; a refusal is reported, never
worked around. Writes DIR/live-check.json (one entry per source) and DIR/live-check.md (what needs a reviewer). Nothing
in the collection changes: a missing quote is a lead for review (the law may have been amended, or the page re-laid out),
not proof the row is wrong. Network use: one request per source; with crawl delays a full run takes tens of minutes.
"""
import argparse
from urllib.error import HTTPError
import json
import re
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lib.net as net
from lib.telecom_evidence import extract, load as load_text
from lib.telecom_state_scope import load


def norm(text):
    return ' '.join((text or '').split())


def loose(text):
    """Letters and digits only, for telling a re-layout (punctuation, quotes, hyphens) from a changed text."""
    return re.sub(r'[^a-z0-9]+', '', (text or '').lower())


def live_text(rec):
    return norm('\n'.join(rec['pages']) if rec['format'] == 'pdf' else rec['text'])


def fetch_live(url, fmt):
    """Extracted live text. A source archived as plain text that now comes back as a web page is read as HTML."""
    try:
        body = net.get(url)
    except (net.Refused, OSError) as first:
        if isinstance(first, HTTPError):  # the server answered and refused: a 403 is a block, never retried another way
            raise  # TLS urllib cannot negotiate: robots.txt and page again over curl
        try:
            body = net.get(url, transport='curl')
        except Exception:
            raise first
    if fmt == 'txt' and body.lstrip()[:1] == b'<':
        fmt = 'html'
    return extract('live', body, fmt)


def check(source, rows, fetch=None, archived_chars=None):
    """One source: status ok / relaid / changed / unreadable / refused / error, with the rows whose quote is missing.
    unreadable: the live page has under a quarter of the archived text (a JavaScript shell or an error page), so a missing
    quote says nothing about the law."""
    fetch = fetch or fetch_live
    try:
        rec = fetch(source['url'], source['format'])
    except net.Refused as e:
        return dict(status='refused', reason=str(e)[:300])
    except Exception as e:  # HTTP error, timeout, unreadable bytes
        return dict(status='error', reason=f'{type(e).__name__}: {e}'[:300])
    text = live_text(rec)
    if archived_chars and len(text) < archived_chars / 4:
        return dict(status='unreadable', reason=f'live text {len(text)} chars against {archived_chars} archived')
    missing, relaid = [], []
    for p in rows:
        if norm(p['evidence']) in text:
            continue
        (relaid if loose(p['evidence']) in loose(text) else missing).append(p['id'])
    status = 'changed' if missing else ('relaid' if relaid else 'ok')
    return dict(status=status, missing=missing, relaid=relaid, chars=len(text))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--state', action='append', help='only rows of this state (repeatable)')
    ap.add_argument('--limit', type=int, help='check at most this many sources')
    a = ap.parse_args()
    _, provisions, sources = load()
    rows = defaultdict(list)
    for p in provisions:
        if not a.state or p['state'] in a.state:
            rows[p['source_id']].append(p)
    keys = sorted(rows)[:a.limit] if a.limit else sorted(rows)
    a.out.mkdir(parents=True, exist_ok=True)
    report = {}
    for i, k in enumerate(keys, 1):
        report[k] = dict(url=sources[k]['url'], rows=[p['id'] for p in rows[k]], **check(sources[k], rows[k], archived_chars=len(live_text(load_text(sources[k])))))
        print(f"[{i}/{len(keys)}] {report[k]['status']:8} {k}", flush=True)
        (a.out / 'live-check.json').write_text(json.dumps(report, indent=1) + '\n')  # resumable record of progress
    by = defaultdict(list)
    for k, r in report.items():
        by[r['status']].append(k)
    lines = [f"# Live source check, {datetime.now(timezone.utc).date()}", '',
             ', '.join(f'{s}: {len(v)}' for s, v in sorted(by.items())) + f' (of {len(report)} sources)', '',
             'changed: a quote is no longer in the live text (amended, repealed or moved). relaid: the words are there but '
             'punctuation or spacing differs. unreadable: the live page has little text (a script shell), so nothing was compared. '
             'refused/error: not checked; never worked around.', '']
    for status in ('changed', 'relaid', 'unreadable', 'refused', 'error'):
        lines += [f'## {status} ({len(by[status])})', '']
        for k in by[status]:
            r = report[k]
            detail = ', '.join(r.get('missing') or r.get('relaid') or []) or r.get('reason', '')
            lines.append(f"- `{k}` {r['url']}: {detail}")
        lines.append('')
    (a.out / 'live-check.md').write_text('\n'.join(lines))
    print('\n'.join(lines[:3]))


if __name__ == '__main__':
    main()
