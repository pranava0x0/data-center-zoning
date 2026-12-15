"""Verify and merge researched fiber/telecom findings into the telecom collection.

    python3 scripts/collectors/telecom_intake.py findings.json            # dry run: fetch, verify, report; writes nothing
    python3 scripts/collectors/telecom_intake.py findings.json --apply    # archive sources, add rows, update the state matrix

findings.json is a JSON array. Every item has `kind`, `state`, `url` and `source_title`:

  kind "provision"  a requirement quoted from an official source. Also: quote (at most 25 words, verbatim), format
                    (html|pdf), page (PDF page, optional), jurisdiction, jurisdiction_type (state|county|municipality|town|
                    township), geoid, record_type, title, summary, brief, locator, category, issuer, scope_class
                    (general|data_center_specific|large_load_specific), scope_basis, status_reported, document_status
                    (adopted|agency_guidance|official_announcement|filed_proposal), optional effective, id, hold_reason.
                    State-level rows need `dimension` (a key from data/telecom/state_scope.json); local rows must not
                    have one. filed_proposal rows are held and need hold_reason.
  kind "none_found" an official source was checked and has nothing applicable to `dimension`. Also: result (what was
                    checked and what it says instead), date (ISO; default today).
  kind "blocked"    an official source could not be retrieved. Also: result (why), date.
  none_found and blocked items may set `replaces: true` to withdraw the cell's earlier answers when a reviewer found them
  unsupported; without it a blocked result never overrides a none_found.

A provision is accepted only when its source is retrieved through lib/net.py (robots.txt and crawl delay honored) and the
quote appears in the extracted text (on the cited page for a PDF). A refused or failed fetch becomes a `blocked` cell for a
state-level item. Nothing is published from a search snippet. After --apply, run
scripts/collectors/virginia/statewide/telecom_right_of_way.py and scripts/pipeline/telecom_state_scope.py.
"""
import argparse
from urllib.error import HTTPError
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lib.net as net
from lib.telecom_evidence import extract, store, load as load_text
from lib.telecom_state_scope import load, problems

R = Path(__file__).resolve().parents[2]
D = R / 'data/telecom'
KINDS = ('provision', 'none_found', 'blocked')
REQUIRED = ('jurisdiction', 'jurisdiction_type', 'geoid', 'record_type', 'title', 'summary', 'brief', 'locator', 'category', 'issuer',
            'scope_class', 'scope_basis', 'status_reported', 'document_status', 'quote', 'format')
JTYPES = ('state', 'county', 'municipality', 'town', 'township')
SCOPES = ('general', 'data_center_specific', 'large_load_specific')
DOCS = ('adopted', 'agency_guidance', 'official_announcement', 'filed_proposal')
CONTENT = {'pdf': 'application/pdf', 'html': 'text/html'}
# The collector's scope rule (telecom_right_of_way.scope_check), applied here so a dry run catches what the build would reject.
DC_WORDS = re.compile(r'data[\s_-]*(?:storage[\s_-]*)?cent(?:er|re)|datacent|hyperscale|colocation', re.I)
LARGE_LOAD = re.compile(r'large[\s-]*loads?|high[\s-]*(?:energy|load)|megawatt|\bMW\b', re.I)


def scope_problem(item, rec, page):
    quote = norm(item['quote'])
    if item['scope_class'] == 'general':
        return 'general scope but the quote names data centers or large loads' if DC_WORDS.search(quote) or LARGE_LOAD.search(quote) else None
    term = DC_WORDS if item['scope_class'] == 'data_center_specific' else LARGE_LOAD
    if term.search(quote):
        return None
    text = norm(rec['pages'][page - 1]) if rec['format'] == 'pdf' and page else norm('\n'.join(rec['pages']) if rec['format'] == 'pdf' else rec['text'])
    if page and term.search(text) and term.search(item['scope_basis']):
        return None
    for m in re.finditer(re.escape(quote), text):
        if term.search(text[max(0, m.start() - 1500):m.end() + 1500]):
            return None
    return 'specific scope without the defining term in the quote, the cited page, or 1,500 characters around it'


def norm(text):
    return ' '.join(text.split())


def slug(text, n=48):
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', text.lower())).strip('-')[:n].strip('-')


def shape(item, dims):
    """Structural problems with one finding, before any network use."""
    out = []
    if item.get('kind') not in KINDS:
        return ['kind must be one of ' + ', '.join(KINDS)]
    for k in ('state', 'url', 'source_title'):
        if not item.get(k):
            out.append('missing ' + k)
    if not re.match(r'https?://', item.get('url', '')):
        out.append('url must be http(s)')
    dim = item.get('dimension')
    if item['kind'] != 'provision':
        if dim not in dims:
            out.append('none_found and blocked need a known dimension')
        if not item.get('result'):
            out.append('missing result')
        return out
    out += ['missing ' + k for k in REQUIRED if not item.get(k)]
    if item.get('jurisdiction_type') not in JTYPES:
        out.append('jurisdiction_type must be one of ' + ', '.join(JTYPES))
    if item.get('scope_class') not in SCOPES:
        out.append('unknown scope_class')
    if item.get('document_status') not in DOCS:
        out.append('unknown document_status')
    if item.get('format') not in CONTENT:
        out.append('format must be html or pdf')
    if item.get('jurisdiction_type') == 'state' and dim not in dims:
        out.append('state-level provision needs a known dimension')
    if item.get('jurisdiction_type') != 'state' and dim:
        out.append('local provision must not carry a state dimension')
    if item.get('document_status') == 'filed_proposal' and not item.get('hold_reason'):
        out.append('filed_proposal needs hold_reason')
    if item.get('record_type') == 'agency_guidance' and item.get('document_status') == 'adopted':
        out.append('agency guidance cannot be document_status adopted (use agency_guidance)')
    if item.get('document_status') == 'adopted' and not item.get('url', '').startswith('https://'):
        out.append('adopted provision needs an https URL')
    if len(norm(item.get('quote', '')).split()) > 25:
        out.append('quote longer than 25 words')
    return out


def fetch(url, fmt):
    """(record, body) through the polite fetcher; raises on refusal or failure. A host whose TLS urllib cannot negotiate
    (its robots.txt then reads as unreachable, i.e. disallow-all) is retried over curl, which reads robots.txt again
    through curl and honors it the same way; a genuine disallow is refused on both."""
    try:
        body = net.get(url)
    except (net.Refused, OSError) as first:
        if isinstance(first, HTTPError):  # the server answered and refused: a 403 is a block, never retried another way
            raise
        try:
            body = net.get(url, transport='curl')
        except Exception:
            raise first
    return extract('intake', body, fmt), body


def quote_pages(rec, quote):
    q = norm(quote)
    if rec['format'] == 'pdf':
        return [i + 1 for i, p in enumerate(rec['pages']) if q in norm(p)]
    return [0] if q in norm(rec['text']) else []


def run(items, apply=False, today=None):
    today = today or date.today().isoformat()
    registry, provisions, sources = load()
    dims = [d['key'] for d in registry['dimensions']]
    by_url = {s['url']: k for k, s in sources.items()}
    ids = {p['id'] for p in provisions}
    url_of = {k: s['url'] for k, s in sources.items() if s}
    seen = {(url_of.get(p['source_id']), norm(p['evidence'])) for p in provisions}  # applying a file twice must not duplicate rows
    fetched, results = {}, []
    for n, item in enumerate(items):
        label = f"#{n} {item.get('state')} {item.get('dimension') or item.get('jurisdiction', '')}: {item.get('title') or item.get('source_title', '')}"[:120]
        errs = shape(item, dims)
        if errs:
            results.append(dict(item=label, outcome='rejected', reasons=errs))
            continue
        if item['kind'] != 'provision':
            results.append(dict(item=label, outcome=item['kind'], cell=(item['state'], item['dimension']), replaces=bool(item.get('replaces')),
                                entry=dict(url=item['url'], source_title=item['source_title'], date=item.get('date', today), result=item['result'], kind=item['kind'])))
            continue
        if (item['url'], norm(item['quote'])) in seen:
            results.append(dict(item=label, outcome='rejected', reasons=['this quote from this source is already in the collection or earlier in this file']))
            continue
        key = by_url.get(item['url'])
        try:
            if key and sources.get(key):  # archived before this run
                body = None
                rec = load_text(sources[key])
                pages = quote_pages(rec, item['quote'])
            else:
                if item['url'] not in fetched:
                    fetched[item['url']] = fetch(item['url'], item['format'])
                rec, body = fetched[item['url']]
                pages = quote_pages(rec, item['quote'])
                if key:  # second item from a source new in this run: archive it once, under the first item's key
                    body = None
        except Exception as e:  # refused by robots.txt, crawl delay, HTTP error or unreadable bytes
            reason = f'{type(e).__name__}: {e}'[:300]
            out = dict(item=label, outcome='blocked' if item['jurisdiction_type'] == 'state' else 'rejected', reasons=[reason])
            if item['jurisdiction_type'] == 'state':
                out.update(cell=(item['state'], item['dimension']), entry=dict(url=item['url'], source_title=item['source_title'], date=today,
                                                                                result='Retrieval failed (' + reason + '); nothing could be verified or archived.', kind='blocked'))
            results.append(out)
            continue
        if not pages:
            results.append(dict(item=label, outcome='rejected', reasons=['quote not found in the retrieved text']))
            continue
        page = item.get('page') if item.get('page') in pages else (pages[0] or None)
        scope = scope_problem(item, rec, page)
        if scope:
            results.append(dict(item=label, outcome='rejected', reasons=[scope]))
            continue
        pid = item.get('id') or f"{item['state'].lower()}-{item.get('dimension') or 'local'}-{slug(item['title'], 40)}".replace('_', '-')
        while pid in ids:
            pid += '-2'
        ids.add(pid)
        seen.add((item['url'], norm(item['quote'])))
        if not key:
            key = slug(item['state'] + ' ' + item['source_title'], 40)
            while key in sources:
                key += '-2'
            by_url[item['url']] = key
            sources[key] = None  # reserve; filled on apply
        row = dict(id=pid, state=item['state'], jurisdiction=item['jurisdiction'], geoid=str(item['geoid']), record_type=item['record_type'],
                   title=item['title'], issuer=item['issuer'], brief=item['brief'], summary=item['summary'], source_id=key, locator=item['locator'],
                   evidence=norm(item['quote']), category=item['category'], scope_class=item['scope_class'], scope_basis=item['scope_basis'],
                   status_reported=item['status_reported'], jurisdiction_type=item['jurisdiction_type'], document_status=item['document_status'],
                   publication_status='held' if item['document_status'] == 'filed_proposal' else 'published')
        for k in ('effective', 'hold_reason'):
            if item.get(k):
                row[k] = item[k]
        if page:
            row['page'] = page
        if item.get('dimension'):
            row['state_dimension'] = item['dimension']
        results.append(dict(item=label, outcome='accepted', row=row, source=(key, item, body)))
    if apply:
        write(results, registry, provisions)
    return results


def merge_cells(results, registry):
    """Record none_found and blocked results in the registry. A none_found settles a blocked cell; a blocked result never
    overrides a none_found unless the item says `replaces`, which withdraws the cell's earlier answers (a reviewer found
    them unsupported) and sets the new status."""
    for r in results:
        if r['outcome'] in ('none_found', 'blocked') and 'cell' in r:
            st, dim = r['cell']
            cells = registry['states'][st].setdefault('cells', {})
            cell = cells.setdefault(dim, dict(status=r['outcome'], searched=[]))
            if r.get('replaces'):
                cell.update(status=r['outcome'], searched=[])
            elif cell['status'] == 'blocked' and r['outcome'] == 'none_found':
                cell['status'] = 'none_found'
            if r['entry'] not in cell['searched']:
                cell['searched'].append(r['entry'])


def write(results, registry, provisions):
    sources = json.loads((D / 'sources.json').read_text())
    for r in results:
        if r['outcome'] != 'accepted':
            continue
        key, item, body = r['source']
        if body is not None and key not in sources:
            receipt = store(key, body, item['format'])
            sources[key] = dict(url=item['url'], title=item['source_title'], capture_method='HTTP response', **receipt, content_type=CONTENT[item['format']],
                                retrieved_at=datetime.now(timezone.utc).replace(microsecond=0).isoformat(), status='retrieved')
        provisions.append(r['row'])
    merge_cells(results, registry)
    # A cell that now has reviewed provisions needs no none_found or blocked entry; keep blocked notes as history.
    found = {(p['state'], p.get('state_dimension')) for p in provisions if p['jurisdiction_type'] == 'state'}
    for st, entry in registry['states'].items():
        for dim in list(entry.get('cells', {})):
            if (st, dim) in found and entry['cells'][dim]['status'] == 'none_found':
                del entry['cells'][dim]
    registry['as_of'] = date.today().isoformat()
    errs = problems(registry, provisions, sources)
    if errs:
        raise SystemExit('Not written; the merged data would fail validation:\n  ' + '\n  '.join(errs))
    (D / 'sources.json').write_text(json.dumps(sources, indent=2, ensure_ascii=False) + '\n')
    (D / 'provisions.json').write_text(json.dumps(provisions, indent=2, ensure_ascii=False) + '\n')
    (D / 'state_scope.json').write_text(json.dumps(registry, indent=2, ensure_ascii=False) + '\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('findings', type=Path)
    ap.add_argument('--apply', action='store_true', help='archive sources and write data/telecom files')
    ap.add_argument('--report', type=Path, help='write the per-item outcome list as JSON')
    a = ap.parse_args()
    results = run(json.loads(a.findings.read_text()), apply=a.apply)
    summary = {}
    for r in results:
        summary[r['outcome']] = summary.get(r['outcome'], 0) + 1
        if r['outcome'] == 'rejected' or (r['outcome'] == 'blocked' and r.get('reasons')):
            print(f"{r['outcome']:9} {r['item']}: {'; '.join(r['reasons'])}")
    print(('Applied' if a.apply else 'Dry run (nothing written)') + ': ' + ', '.join(f'{k} {v}' for k, v in sorted(summary.items())))
    if a.report:
        a.report.write_text(json.dumps([{k: v for k, v in r.items() if k != 'source'} for r in results], indent=1, default=str) + '\n')


if __name__ == '__main__':
    main()
