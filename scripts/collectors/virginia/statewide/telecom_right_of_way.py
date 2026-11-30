"""Replay reviewed telecom evidence (Virginia permits and rules, Ohio and Texas rules, data center fiber records). Network retrieval never publishes new claims.

Snapshots and their SHA-256 receipts live in data/telecom so a fresh checkout works offline.
This collector writes only output/telecom/ and viewer/telecom.js.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
import csv
import hashlib
import html
import json
import re
import io
from datetime import datetime
from functools import lru_cache
from lib.discovery import HTML, dump
from lib.telecom_coverage import assess, authority_frame
from lib.telecom_row_control import assess as road_maintenance, URBAN_SOURCE as ROAD_URBAN, COUNTY_SOURCE as ROAD_COUNTY, pdf_lines, geoids as road_geoids
from collections import Counter

R = Path(__file__).resolve().parents[4]
D = R / 'data/telecom'
O = R / 'output/telecom'


def text(raw):
    parser = HTML()
    parser.feed(raw)
    return ' '.join(' '.join(parser.parts).split())


def iso(value):
    return datetime.strptime(value, '%m/%d/%Y').date().isoformat() if value else None


def parse_vdot(raw):
    fields = {text(k): text(v) for k, v in re.findall(r'<h6[^>]*>(.*?)</h6>\s*<p[^>]*>(.*?)</p>', raw, re.S)}
    applicant = re.search(r'Applicant Name</(?:h\d|label)>\s*<p[^>]*>(.*?)</p>', raw, re.S)
    if not applicant:
        # The header uses a div rather than p in some portal editions.
        lines = text(raw).split('Applicant Name', 1)[1].split('On this page', 1)[0].strip()
        fields['Applicant Name'] = lines
    else:
        fields['Applicant Name'] = text(applicant[1])
    rows = []
    for block in re.findall(r'<tr[^>]*>(.*?)</tr>', raw, re.S):
        cells = [text(v) for v in re.findall(r'<td[^>]*>(.*?)</td>', block, re.S)]
        if len(cells) == 11:
            rows.append(dict(zip(['step', 'substep', 'description', 'target_start', 'target_end', 'actual_start', 'actual_end', 'assignee', 'target_duration', 'actual_duration', 'status'], cells)))
    return fields, rows


DC_WORDS = re.compile(r'data[\s_-]*cent(?:er|re)|datacent|hyperscale|colocation', re.I)
LOCALITIES = {'Loudoun County': ('VA', '51107'), 'Fairfax County': ('VA', '51059'), 'Prince William County': ('VA', '51153')}
STATES = {'VA': 'Virginia', 'OH': 'Ohio', 'TX': 'Texas', 'OR': 'Oregon'}
NO_DC_LINK = 'The archived sources do not establish that this work serves a data center.'
SCOPES = ('data_center_specific', 'large_load_specific', 'general')
LARGE_LOAD = re.compile(r'large[\s-]*loads?|high[\s-]*(?:energy|load)|megawatt|\bMW\b', re.I)


FEATURES = json.loads((D / 'feature_dictionary.json').read_text())['features']
# Terms match whole words (with a plural), so "fee" does not match "feet"; a trailing * marks a stem ("restor*").
TERMS = {f['key']: re.compile('|'.join(r'\b' + re.escape(t.rstrip('*')) + (r'\w*' if t.endswith('*') else r'(?:e?s)?\b') for t in f['terms'])) for f in FEATURES if f['terms']}
NUMBERS = [(re.compile(r'\$\s?([\d,]+(?:\.\d+)?)'), 'USD'), (re.compile(r'(\d+(?:\.\d+)?)\s?(?:percent|%)'), 'percent'),
           (re.compile(r'(\d+)(?:st|nd|rd|th)? (?:calendar |business |working )?days?\b', re.I), 'days'),
           (re.compile(r'(\d+(?:\.\d+)?)\s?(?:inches|inch|in\.)', re.I), 'in'), (re.compile(r'(\d+(?:\.\d+)?)\s?(?:feet|foot|ft\.?)\b', re.I), 'ft')]


# Features that need more than a keyword (a decision deadline needs a period of time next to a review action).
PATTERNS = {f['key']: re.compile('|'.join(f['patterns'])) for f in FEATURES if f.get('patterns')}

RATE = re.compile(r'\s*(?:per\b|/|each\b|for each\b|an?\s+(?:day|week|month|year|foot|linear|square)\b)', re.I)
EXAMPLE = re.compile(r'\b(?:example|e\.g\.|for instance|such as|illustrat\w*)', re.I)

# A clause that reports what the source does not say ("no fee, bond or telecom rule is stated") is not a requirement.
# Prohibitions and conditions ("may not require", "without a permit", "no later than") are requirements and stay.
ABSENCE = re.compile(r"\b(?:no|not|none)\b[^.;:]*\b(?:stated|described|found|specified|listed|identified|mentioned|given|shown)\b"
                     r"|\b(?:states?|supplies|describes?|has|have|gives?|lists?|names?)\s+no\b"
                     r"|\b(?:does|do|did)\s+not\s+(?:establish|state|describe|name|specify|mention|list|set)\b", re.I)


def stated(text):
    """The text with absence clauses removed, so missing information is never classified as a requirement."""
    return ' '.join(c for c in re.split(r'(?<=[.;:])\s+', text) if not ABSENCE.search(c))


def first(text):
    """First specific dictionary feature whose terms appear; the generic permit_required is the caller's default."""
    return next((f['key'] for f in FEATURES if f['key'] != 'permit_required' and (f['key'] in TERMS and TERMS[f['key']].search(text) or f['key'] in PATTERNS and PATTERNS[f['key']].search(text))), None)


def feature_for(p):
    """Dictionary feature by keyword rule; value only when the quote states a number in that feature's units.

    A metric a reviewer recorded on the research row (feature, value, units, comparator) is kept as written."""
    if p.get('feature'):
        return dict(feature=p['feature'], feature_value=p.get('value'), feature_units=p.get('units'), feature_comparator=p.get('comparator'),
                    feature_value_type='reviewed metric', feature_basis='metric recorded on the reviewed research row')
    if p['scope_class'] != 'general':
        key = 'data_center_condition'
    elif p.get('framework_role') == 'state_framework' and not re.search(r'small cell|network node|wireless', p['title'] + p['summary'], re.I):
        key = 'authority_framework'
    else:
        # The title says what the requirement is. The summary often lists accompanying conditions (a surety row that
        # also mentions the $100 permit fee), so it is read only when the title matches nothing; then a combined
        # category ("Bonds and insurance"), then the quoted passage. A quote that itself names a one-time fee wins
        # over a generic title, because the exported number comes from that quote.
        title, quote, summary = (stated(p[k]).lower() for k in ('title', 'evidence', 'summary'))
        # A one-time application or permit fee is not the recurring right-of-way use fee.
        fee = lambda t: 'permit_fee' if re.search(r'application fee|permit fee|non-?refundable|inspection fee', t) and not re.search(r'access line|per node|annual', p['evidence'], re.I) else None
        key = (fee(title) or fee(quote) or first(title) or fee(summary) or first(summary)
               or first(p['category'].lower()) or first(quote) or 'permit_required')
    units = next((f.get('units', []) for f in FEATURES if f['key'] == key), [])
    for pattern, unit in NUMBERS:
        m = pattern.search(p['evidence'])
        if m and any(u.startswith(unit) for u in units):
            if unit == 'USD' and re.search(r'per access line', p['evidence'], re.I):
                unit = 'USD per access line'
            # "$10 per each 100 linear feet" is a rate, and "(example $10 ...)" is an illustration. Neither is a flat
            # amount in the feature's units, so the number stays in the quote and no value is set.
            elif RATE.match(p['evidence'][m.end():]) or EXAMPLE.search(p['evidence'][:m.start()]):
                return dict(feature=key, feature_value=None, feature_units=None, feature_comparator=None, feature_value_type='qualitative',
                            feature_basis='keyword rule on title, then summary, category and quote; the quoted amount is a rate or an example, so no value is set')
            q = p['evidence'].lower()
            comparator = '>=' if re.search(r'minimum|at least|not less than', q) else '<=' if re.search(r'maximum|not exceed|no more than|not later than|within', q) else '='
            return dict(feature=key, feature_value=float(m[1].replace(',', '')), feature_units=unit, feature_comparator=comparator, feature_value_type='stated in quote', feature_basis='keyword rule on title, then summary, category and quote; number read from the quote')
    return dict(feature=key, feature_value=None, feature_units=None, feature_comparator=None, feature_value_type='qualitative', feature_basis='keyword rule on title, then summary, category and quote')


def framework_role(p):
    """State law that caps fees, sets shot clocks or limits local authority is kept apart from the local rule it bounds."""
    if p['category'] == 'Data center network equipment':
        return 'state_tax_incentive'
    if p['record_type'] == 'rezoning_proffer':
        return 'project_condition'
    if p['jurisdiction_type'] == 'state':
        return {'statute': 'state_framework', 'historical_session_law': 'state_framework', 'regulation': 'state_agency_rule', 'executive_directive': 'state_executive_directive'}.get(p['record_type'], 'state_agency_guidance')
    return 'local_guidance' if p['record_type'] == 'agency_guidance' else 'local_rule'


def scope_check(p, source):
    """Hold the scope label to the text. A specific label needs the defining term in the quoted passage, the cited
    page, or the cited section's own heading (named in scope_basis); a general label must not quote a specific term."""
    term = DC_WORDS if p['scope_class'] == 'data_center_specific' else LARGE_LOAD
    if p['scope_class'] == 'general':
        if DC_WORDS.search(p['evidence']) or LARGE_LOAD.search(p['evidence']):
            raise ValueError('General scope but the quote names data centers or large loads: ' + p['id'])
        return 'general: quote names no data center or large-load term'
    if term.search(p['evidence']):
        return 'specific: term in quoted passage'
    if p.get('page') and term.search(source_text(source, p['page'])) and term.search(p['scope_basis']):
        return 'specific: term on cited page and in the scope basis'
    whole = source_text(source)
    for m in re.finditer(re.escape(p['evidence']), whole):
        if term.search(whole[max(0, m.start() - 1500):m.end() + 1500]):
            return 'specific: term within 1,500 characters of the quote'
    raise ValueError('Specific scope without the defining term in the quote or cited page: ' + p['id'])


def source_text(source, page=None):
    return _source_text(source['path'], page)


@lru_cache(maxsize=None)
def _source_text(rel, page):
    path = R / rel
    if path.suffix == '.pdf':
        from pypdf import PdfReader
        pages = PdfReader(str(path)).pages
        return ' '.join(' '.join(p.extract_text().split()) for p in ([pages[page - 1]] if page else pages))
    return text(path.read_text())


def say_date(value):
    d = datetime.strptime(value, '%m/%d/%Y')
    return d.strftime('%B ') + str(d.day) + d.strftime(', %Y')


def csv_write(path, rows, keys=None):
    keys = keys if keys is not None else list(dict.fromkeys(k for row in rows for k in row))
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        for row in rows:
            out = {}
            for k in keys:
                v = row.get(k)
                s = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else '' if v is None else str(v)
                out[k] = "'" + s if s.startswith(('=', '+', '-', '@', '\t', '\r')) else s
            w.writerow(out)


def build():
    sources = json.loads((D / 'sources.json').read_text())
    for key, s in sources.items():
        if s['status'] != 'retrieved':
            continue
        if hashlib.sha256((R / s['path']).read_bytes()).hexdigest() != s['sha256']:
            raise ValueError('Source bytes changed: ' + key)
    # Validate the two-stage easement fixture against whole primary PDF pages, not a search snippet.
    from pypdf import PdfReader
    for key,page,anchor in [('fairfax-april',30,'Authorized the advertisement'),('fairfax-may',36,'prepare and execute')]:
        body=' '.join(PdfReader(R/sources[key]['path']).pages[page-1].extract_text().split())
        if anchor not in body or '6900' not in body or 'MetroDuct' not in body:raise ValueError('Easement source changed: '+key)
    provisions = json.loads((D / 'provisions.json').read_text())
    for p in provisions:
        s = sources[p['source_id']]
        if s['status'] != 'retrieved' or p.get('publication_status') not in ('published', 'held'):
            raise ValueError('Unreviewed source or publication status: ' + p['id'])
        # A state statute that empowers or limits counties or townships is issued by the state: its applicability goes
        # in applies_to, or the row is published as a local rule and dropped from the state's framework links.
        if len(str(p.get('geoid') or '')) == 2 and p['jurisdiction_type'] != 'state':
            raise ValueError('Statewide GEOID with a non-state jurisdiction type: ' + p['id'])
        if p['record_type']=='rezoning_proffer' and p['publication_status']!='held':
            raise ValueError('Proffer adoption requires separate reviewed evidence: ' + p['id'])
        if p['evidence'] not in source_text(s, p.get('page')):
            raise ValueError('Evidence no longer matches: ' + p['id'])
        if len(p['evidence'].split()) > 25 or p['scope_class'] not in SCOPES or not p.get('scope_basis'):
            raise ValueError('Quote too long or scope missing: ' + p['id'])
        p['scope_check'] = scope_check(p, s)
        p['framework_role'] = framework_role(p)
        p.update(feature_for(p))
        p.update(technology='fiber_telecom', url=s['url'], source_title=s['title'], source_sha256=s['sha256'], retrieved_at=s['retrieved_at'], source_capture_method=s.get('capture_method','HTTP response'))
    frameworks = {}
    for p in provisions:
        if p['framework_role'] == 'state_framework' and p['publication_status'] == 'published':
            frameworks.setdefault(p['state'], []).append(p['id'])
    for p in provisions:
        p['state_framework_ids'] = frameworks.get(p['state'], []) if p['framework_role'].startswith('local') else []
    instruments, events, locations = [], [], []
    for key, source in sources.items():
        if not re.fullmatch(r'vdot-\d+', key) or source['status'] != 'retrieved':
            continue
        fields, timeline = parse_vdot((R / source['path']).read_text())
        if fields.get('Application Type') != 'Utility - Fiber Optic' or fields.get('Agency Name') != 'VDOT':
            raise ValueError('Not a VDOT wireline record: ' + key)
        locality = fields['Locality']
        if locality not in LOCALITIES:
            raise ValueError('Unreviewed locality: ' + locality)
        if DC_WORDS.search(text((R / source['path']).read_text())):
            raise ValueError('Record mentions a data center; classify by hand: ' + key)
        received = next((t['actual_end'] for t in timeline if t['step'] == 'Application Received' and t['actual_end']), None)
        iid = 'va-' + key
        approved = fields['Application Status'] == 'APPROVED' and any(t['step']=='Permit Determination' and t['status']=='Complete' and t['actual_end'] for t in timeline)
        instrument = dict(id=iid, project_id=None, technology='fiber_telecom', title=fields['Application Type'] + ' — ' + fields['Application Number'], title_basis='agency type and application number', identifier=fields['Application Number'], identifier_type='application_number', instrument_type='land_use_permit' if approved else 'application', issuer='Virginia Department of Transportation', issuer_role='permitting agency', authority_geoid='51', state='VA', row_controller='VDOT (permit authority); fee ownership not established', row_control_basis='VDOT land-use register; 24VAC30-151-20', row_control_source_url=sources['va-authority']['url'], applicant=fields['Applicant Name'], status=fields['Application Status'], validity='unconfirmed', description=fields['Application Description'], original_target=iso(fields.get('Target Completion Date')), revised_target=iso(fields.get('Revised Target Date')), completion_date=iso(fields.get('Completion Date')), data_center_relationship='not established', scope_class='general', scope_basis=NO_DC_LINK, brief=f"{fields['Applicant Name']}: VDOT fiber optic permit application {fields['Application Number']}" + (f', received {say_date(received)}' if received else '') + f"; the register shows {fields['Application Status'].lower()}.", source_title=source['title'], source_id=key, url=source['url'], locator='Application Details; Application Process Details', source_sha256=source['sha256'], retrieved_at=source['retrieved_at'], source_inconsistency=any(t['status'] == 'In Progress' for t in timeline) and approved)
        instruments.append(instrument)
        locations.append(dict(id=iid + '-location', instrument_id=iid, state=LOCALITIES[locality][0], locality=locality, geoid=LOCALITIES[locality][1], location_basis='agency-reported locality', geometry=None))
        # Preserve duplicated/repeated source steps as evidence; deduplicate identical event observations.
        seen = set()
        for t in timeline:
            if not t['actual_end'] or t['status'] != 'Complete':
                continue
            signature = (t['step'], t['substep'], t['actual_start'], t['actual_end'], t['assignee'])
            if signature in seen:
                continue
            seen.add(signature)
            event_id = iid + '-' + hashlib.sha256('|'.join(signature).encode()).hexdigest()[:12]
            events.append(dict(id=event_id, instrument_id=iid, action=t['step'] + ': ' + t['substep'], date=iso(t['actual_end']), date_role='actual step end', actual_start=iso(t['actual_start']), target_start=iso(t['target_start']), target_end=iso(t['target_end']), status=t['status'], assignee=t['assignee'], description=t['description'], scope_class='general', scope_basis=NO_DC_LINK, brief=f"{t['assignee']} completed this step on {say_date(t['actual_end'])}.", source_title=source['title'], url=source['url'], locator='Application Process Details: ' + t['step'] + ' / ' + t['substep'], source_sha256=source['sha256'], source_id=key))
    iid = 'va-fairfax-newington-easement'
    s = sources['fairfax-may']
    instruments.append(dict(id=iid, project_id=None, technology='fiber_telecom', title='Fiber optic easement — 6900 Newington Road', title_basis='synthesized from Board item', identifier=None, identifier_type='not published', instrument_type='easement_authorization', issuer='Fairfax County Board of Supervisors', issuer_role='authorizes conveyance', authority_geoid='51059', row_controller='Fairfax County Board of Supervisors (property reported County-owned in the May 21, 2024 source; current ownership not rechecked)', row_control_basis='May 21, 2024 Board Summary, item 51', row_control_source_url=s['url'], applicant='MetroDuct Systems VA LLC', state='VA', scope_class='general', scope_basis=NO_DC_LINK, brief='The Board authorized staff to prepare and execute a fiber optic easement; no deed or excavation permit appears in the record.', source_title=s['title'], status='Conveyance documentation authorized', validity='Conveyance and current rights unconfirmed', description='The Board authorized staff to prepare and execute easement documents. The record does not establish deed execution, recording, or an excavation permit.', data_center_relationship='not established', source_id='fairfax-may', url=s['url'], locator='Item 51, printed/PDF p. 36', source_sha256=s['sha256'], retrieved_at=s['retrieved_at']))
    locations.append(dict(id=iid + '-location', instrument_id=iid, state='VA', locality='Fairfax County', geoid='51059', location_basis='Board-owned property at 6900 Newington Road; parcels 0994 01 0015 and 0017', geometry=None))
    for source_id, day, action, locator in [('fairfax-april', '2024-04-16', 'Public hearing advertisement authorized', 'Admin 7, printed/PDF p. 30'), ('fairfax-may', '2024-05-21', 'Staff authorized to prepare and execute conveyance documents', 'Item 51, printed/PDF p. 36')]:
        s = sources[source_id]
        events.append(dict(id=iid + '-' + day, instrument_id=iid, action=action, date=day, date_role='Board action', status='Approved', assignee='Fairfax County Board of Supervisors', scope_class='general', scope_basis=NO_DC_LINK, brief=action + '.', source_title=s['title'], url=s['url'], locator=locator, source_id=source_id, source_sha256=s['sha256']))
    state_by_instrument = {l['instrument_id']: l['state'] for l in locations}
    for e in events:
        e['state'] = state_by_instrument[e['instrument_id']]
    coverage = json.loads((D / 'coverage.json').read_text())
    coverage_summary, authorities = assess(coverage, sources)
    road = road_maintenance(authority_frame(), pdf_lines(R / sources[ROAD_URBAN]['path']), pdf_lines(R / sources[ROAD_COUNTY]['path']), sources)
    with (R / 'data/national/jurisdictions.csv').open(newline='') as f:
        census = road_geoids(authority_frame(), csv.DictReader(f))
    for a in authorities:
        a.update(road[a['authority_id']], geoid=census[a['authority_id']])
        a['row_control'] = a['road_maintenance_summary']
    coverage_summary['other_states'] = {st: dict(sorted(Counter(c['source_review'] for c in coverage if c['state'] == st).items()))
                                        for st in sorted({c['state'] for c in coverage} - {'VA'})}
    coverage_summary['other_states_measure'] = 'Authority source checks outside Virginia. No government roster denominator is set for these states; counts are reviewed authorities, not coverage.'
    coverage_summary['road_maintenance'] = dict(
        counts=dict(sorted(Counter(r['road_maintenance'] for r in road.values()).items())),
        measure='Who maintains public streets, from the FY 2026 CTB maintenance payment resolutions. Maintenance decides whose street permit applies; it is not ownership, easement or franchise.',
        inferred_from_absence=sum(r['road_maintenance_evidence'] == 'inferred from absence' for r in road.values()))
    controllers = [a for a in authorities if a['road_maintenance'] != 'vdot_presumed']
    reviewed = sum(a['source_review'] in ('verified', 'partial') for a in controllers)
    coverage_summary['street_authorities'] = dict(numerator=reviewed, denominator=len(controllers), percent=round(100 * reviewed / len(controllers), 1),
        measure='Authorities that maintain their own streets (85 cities and towns, Arlington, Henrico) plus VDOT, with a verified or partial source review. Partial means a permit page or form was read, not the full code.',
        verified=sum(a['source_review'] == 'verified' for a in controllers), national_completeness=None, history_completeness=None)
    result = dict(schema_version='1.1.0', as_of='2026-11-21', provisions=provisions, instruments=sorted(instruments, key=lambda x: x['id']), events=sorted(events, key=lambda x: x['id']), locations=locations, coverage=coverage, coverage_summary=coverage_summary, authority_coverage=authorities)
    O.mkdir(parents=True, exist_ok=True)
    dump(O / 'release.json', result)
    csv_write(O / 'row_control.csv', [dict(authority=a['authority'], jurisdiction_type=a['jurisdiction_type'], geoid=a['geoid'], **road[a['authority_id']]) for a in authorities])
    for name in ['provisions', 'instruments', 'events', 'locations', 'coverage', 'authority_coverage']:
        csv_write(O / (name + '.csv'), result[name])
    fields = list(dict.fromkeys(k for p in provisions for k in p))
    for name, status in [('published','published'),('held','held')]:
        rows = [p for p in provisions if p['publication_status']==status]
        csv_write(O/(name+'.csv'),rows,fields)
    # The 323-entry follow-up queue is downloadable. It is not startup map data.
    viewer_result = {k:v for k,v in result.items() if k not in ('authority_coverage','coverage')}
    # Framework links are download-only; they repeat a state's statute IDs on every local row.
    viewer_result['provisions'] = [{k:v for k,v in p.items() if k != 'state_framework_ids'} for p in provisions]
    viewer_result['coverage_summary'] = {name:{key:coverage_summary[name][key] for key in ('numerator','denominator','percent')} for name in ('pilot','virginia')}
    viewer_result['coverage_summary']['roster_vintage'] = coverage_summary['roster_vintage']
    viewer_result['coverage_summary']['road_maintenance'] = coverage_summary['road_maintenance']['counts']
    # Who maintains the streets, by Census GEOID, for the selected-locality note. VDOT itself is statewide.
    viewer_result['road_maintenance'] = {a['geoid']: [a['road_maintenance'], a['authority'], a['source_review']] for a in authorities if a['jurisdiction_type'] != 'state agency'}
    viewer_result['coverage_summary']['street_authorities'] = {k: coverage_summary['street_authorities'][k] for k in ('numerator', 'denominator', 'percent')}
    (R / 'viewer/telecom.js').write_text('window.TELECOM=' + json.dumps(viewer_result, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(f"Telecom: {len(provisions)} requirements, {len(instruments)} instruments/applications, {len(events)} events")
    print('requirements by state/scope:', dict(sorted(Counter((p['state'], p['scope_class']) for p in provisions).items())))
    state_of = {l['instrument_id']: l['state'] for l in locations}
    print('instruments by state/scope:', dict(sorted(Counter((state_of[i['id']], i['scope_class']) for i in instruments).items())))
    return result


if __name__ == '__main__':
    build()
