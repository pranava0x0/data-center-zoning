"""Check that every published row labeled data-center specific is tied to text that names data centers.

The label is a claim about the instrument, so the audit looks for the defining term where a reader would:
in the quoted passage, near it in the archived source text, or on the cited page of a scanned document.
A row whose whole archived document never names a data center (or the instrument's covered-use term) fails the
build. A general row that quotes a data-center term is reported, since it may be mislabeled.
"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # scripts/ on the import path
import json, re
from collections import Counter
import lib.discovery as c

DC = re.compile(r'data[\s-]*(?:cent(?:er|re)s?|processing|storage)|datacent|server farms?|hyperscale|digital (?:storage|infrastructure|data)|computer (?:storage|processing)|colocation|crypto', re.I)
LARGE = re.compile(r'high[\s-]*(?:energy|impact|load)|large[\s-]*loads?|megawatt|\bMW\b|IT load', re.I)
NEAR = 1500
# General rows whose quote names data processing as one item in a general classification, reviewed by hand.
GENERAL_REVIEWED = {
    'ks-desoto-classification': 'NAICS industry title in a general use-classification table; the row records how a general category is applied.',
}
# Defined terms a code uses in place of "data center": term -> the published definition rule whose quote says the
# term includes data centers. A row whose quote uses the term passes through that definition.
DEFINED_TERMS = {
    'electronic equipment facility': 'dc-dc-eef-definition',
}


def defined_term(r, published):
    for term, rule_id in DEFINED_TERMS.items():
        d = published.get(rule_id)
        if d and d['state'] == r['state'] and DC.search(d['evidence']) and term in r['evidence'].lower():
            return f'specific: defined term ({rule_id})'
    return None


def page_text(r):
    v = r.get('visual_review') or {}
    path = c.CACHE / (r['sha256'] + '.bin')
    if not v.get('page') or not path.exists():
        return ''
    from pypdf import PdfReader
    try:
        return PdfReader(str(path)).pages[v['page'] - 1].extract_text() or ''
    except Exception:
        return ''


def audit(r, published=None):
    specific = r['scope_class'] != 'general'
    term = DC if r['scope_class'] == 'data_center_specific' else LARGE
    if not specific:
        if DC.search(r['evidence']):
            return ('general: reviewed classification row', GENERAL_REVIEWED[r['id']]) if r['id'] in GENERAL_REVIEWED else ('general: quote names a data center term', 'review label')
        return 'general', ''
    if term.search(r['evidence']):
        return 'specific: term in quote', ''
    t = c.CACHE / (r['sha256'] + '.txt')
    text = c.norm(t.read_text()) if t.exists() else ''
    quote = c.norm(r['evidence'])
    # A short quote can recur (a table heading, a clause shared with a battery or wind chapter); any occurrence
    # near the defining term counts, and the locator is what disambiguates which one the row cites.
    for m in re.finditer(re.escape(quote), text):
        if term.search(text[max(0, m.start() - NEAR):m.end() + NEAR]):
            return f'specific: term within {NEAR} characters of quote', ''
    page = page_text(r)
    if page and term.search(page):
        return 'specific: term on cited page', ''
    via = defined_term(r, published or {})
    if via:
        return via, 'the cited code defines the term to include data centers'
    if r.get('visual_review') and not page.strip():
        return 'specific: scanned page, visual review only', r['visual_review'].get('method', '')
    if term.search(text) or term.search(page):
        return 'specific: term elsewhere in instrument', 'read the heading and applicability clause'
    return 'specific: term not found in source', 'fails'


def main():
    rows = [r for r in c.read(c.OUT / 'rules.json', []) if r['check'] in ('snapshot_match', 'visual_source_check')]
    out = []
    published = {r['id']: r for r in rows}
    for r in rows:
        basis, note = audit(r, published)
        t = c.CACHE / (r['sha256'] + '.txt')
        repeats = c.norm(t.read_text()).count(c.norm(r['evidence'])) if t.exists() else None
        out.append(dict(id=r['id'], state=r['state'], jurisdiction=r['jurisdiction'], scope_class=r['scope_class'], basis=basis, note=note, locator=r['locator'], quote_occurrences=repeats))
    counts = Counter(x['basis'] for x in out)
    failed = [x['id'] for x in out if x['basis'] == 'specific: term not found in source']
    c.dump(c.OUT / 'scope_audit.json', dict(
        method='Published rows only. The defining term is searched in the quote, within 1,500 characters of it in the archived text, then on the cited page. A specific label with no term anywhere in the archived instrument fails.',
        counts=dict(sorted(counts.items())), failed=failed,
        repeated_quotes=sorted(x['id'] for x in out if (x['quote_occurrences'] or 0) > 1),
        repeated_quotes_note='The quote appears more than once in the archived text; the locator, not the quote alone, identifies the cited passage.',
        rows=out))
    print('scope audit:', dict(sorted(counts.items())))
    if failed:
        raise SystemExit('Specific scope not supported by source text: ' + ', '.join(failed))


if __name__ == '__main__':
    main()
