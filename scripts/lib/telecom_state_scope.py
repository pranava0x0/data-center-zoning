"""Per-state scope of fiber and telecom requirements that matter to data centers.

The matrix has one cell per area (50 states, DC and five inhabited territories) and question
(data/telecom/state_scope.json, `dimensions`). The `state` field also identifies territories for compatibility.
A cell is `found` only when reviewed provisions exist: a state-level row in data/telecom/provisions.json whose
`state_dimension` names the question. The registry never types `found`; it records searches that found nothing
applicable (`none_found`) and sources that could not be retrieved (`blocked`), each with the URL checked, the date and
the result. Everything else is `not_searched`. Local rules are counted beside the matrix, never inside a state cell.
"""
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path

R = Path(__file__).resolve().parents[2]
D = R / 'data/telecom'
STATUSES = ('found', 'none_found', 'blocked', 'not_searched')
TYPED = ('none_found', 'blocked')
EXPECTED_AREAS = frozenset('AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY AS GU MP PR VI'.split())


def load(root=R):
    d = root / 'data/telecom'
    return (json.loads((d / 'state_scope.json').read_text()), json.loads((d / 'provisions.json').read_text()),
            json.loads((d / 'sources.json').read_text()))


REFUSAL = re.compile(r'robots\.txt|\b40[13]\b|forbidden|crawl delay|refus|javascript', re.I)


def answer(cell):
    """The searched entry that states a typed cell's current answer: the newest entry recorded with the cell's status
    (`kind`, written by intake), else the newest entry (entries are appended in order)."""
    searched = cell.get('searched') or []
    same = [s for s in searched if s.get('kind') == cell.get('status')]
    return (same or searched or [None])[-1]


def row_problems(p, url):
    """Publication rules one row must meet; the site build enforces the same rules much later (tests/test_publication.py)."""
    out, rid = [], p.get('id', '?')
    held = p.get('publication_status') == 'held'
    if p.get('record_type') == 'agency_guidance' and p.get('document_status') == 'adopted':
        out.append('agency guidance cannot be document_status adopted: ' + rid)
    if held != (p.get('document_status') == 'filed_proposal'):
        out.append('held rows, and only held rows, are filed proposals: ' + rid)
    if held and not p.get('hold_reason'):
        out.append('held row needs hold_reason: ' + rid)
    if p.get('document_status') == 'adopted' and url and not url.startswith('https://'):
        out.append('adopted row needs an https source URL: ' + rid)
    return out


def problems(registry, provisions, sources):
    """Every reason the registry and provisions disagree. An empty list means the matrix can be published."""
    out = []
    dims = [d['key'] for d in registry['dimensions']]
    if len(set(dims)) != len(dims):
        out.append('duplicate dimension keys')
    for d in registry['dimensions']:
        if d.get('priority') not in ('core', 'secondary') or not d.get('question'):
            out.append('dimension needs a priority and a question: ' + d['key'])
    states = registry['states']
    if set(states) != EXPECTED_AREAS:
        out.append(f'expected 50 states, DC and five inhabited territories; missing {sorted(EXPECTED_AREAS - set(states))}, unexpected {sorted(set(states) - EXPECTED_AREAS)}')
    ids = [p['id'] for p in provisions]
    if len(set(ids)) != len(ids):
        out.append('duplicate provision ids')
    found = Counter()
    for p in provisions:
        out += row_problems(p, sources.get(p['source_id'], {}).get('url', ''))
        if p['jurisdiction_type'] != 'state':
            if p.get('state_dimension'):
                out.append('local row carries a state_dimension: ' + p['id'])
            continue
        if p.get('state_dimension') not in dims:
            out.append(f"state row without a known state_dimension: {p['id']} ({p.get('state_dimension')})")
            continue
        if p['state'] not in states:
            out.append('state row for a state outside the matrix: ' + p['id'])
            continue
        if p['source_id'] not in sources:
            out.append('state row without an archived source: ' + p['id'])
        found[(p['state'], p['state_dimension'])] += 1
    for st, entry in states.items():
        if not entry.get('name'):
            out.append('state without a name: ' + st)
        for key, cell in entry.get('cells', {}).items():
            where = f'{st}/{key}'
            if key not in dims:
                out.append('unknown dimension in registry: ' + where)
                continue
            if cell.get('status') not in TYPED:
                out.append(f"registry may only type none_found or blocked (found is derived): {where} = {cell.get('status')}")
            if found[(st, key)] and cell.get('status') == 'none_found':
                out.append('none_found contradicts reviewed provisions: ' + where)
            searched = cell.get('searched') or []
            if not searched:
                out.append('none_found or blocked needs at least one searched source: ' + where)
            for s in searched:
                if not re.match(r'https?://', s.get('url', '')):
                    out.append('searched source needs an http(s) URL: ' + where)
                if not s.get('result') or not s.get('source_title'):
                    out.append('searched source needs a title and a result: ' + where)
                try:
                    date.fromisoformat(s.get('date', ''))
                except ValueError:
                    out.append('searched source needs an ISO date: ' + where)
    return out


def matrix(registry, provisions):
    """Rows of (state, dimension) cells with status, provision ids and the searched sources."""
    by_cell, local = {}, Counter()
    for p in provisions:
        if p['jurisdiction_type'] == 'state':
            by_cell.setdefault((p['state'], p['state_dimension']), []).append(p)
        else:
            local[(p['state'], p['scope_class'] != 'general', p['publication_status'])] += 1
    rows = []
    for st, entry in sorted(registry['states'].items()):
        for d in registry['dimensions']:
            ps = by_cell.get((st, d['key']), [])
            cell = entry.get('cells', {}).get(d['key'], {})
            status = 'found' if ps else cell.get('status', 'not_searched')
            rows.append(dict(state=st, state_name=entry['name'], dimension=d['key'], label=d['label'], priority=d['priority'], status=status,
                             published=sum(p['publication_status'] == 'published' for p in ps), held=sum(p['publication_status'] == 'held' for p in ps),
                             provision_ids=[p['id'] for p in ps], briefs=[p['brief'] for p in ps if p['publication_status'] == 'published'],
                             searched=cell.get('searched', [])))
    states = {st: dict(local_dc_specific=sum(v for (s, dc, pub), v in local.items() if s == st and dc and pub == 'published'),
                       local_general=sum(v for (s, dc, pub), v in local.items() if s == st and not dc and pub == 'published'),
                       local_held=sum(v for (s, dc, pub), v in local.items() if s == st and pub == 'held'))
              for st in registry['states']}
    return rows, states


def progress(rows):
    """Share of core cells resolved (found, none_found or blocked), and counts by status."""
    core = [r for r in rows if r['priority'] == 'core']
    by = Counter(r['status'] for r in core)
    resolved = len(core) - by['not_searched']
    out = dict(core_cells=len(core), resolved=resolved, percent=round(100 * resolved / len(core), 1) if core else 0.0,
               by_status={s: by[s] for s in STATUSES}, by_dimension={})
    for key in dict.fromkeys(r['dimension'] for r in core):
        sub = Counter(r['status'] for r in core if r['dimension'] == key)
        out['by_dimension'][key] = {s: sub[s] for s in STATUSES}
    states = Counter()
    for r in core:
        states[r['state']] += r['status'] != 'not_searched'
    n = len({r['dimension'] for r in core})
    out['states_complete'] = sum(v == n for v in states.values())
    out['states_started'] = sum(v > 0 for v in states.values())
    out['jurisdiction_count'] = len(states)
    return out
