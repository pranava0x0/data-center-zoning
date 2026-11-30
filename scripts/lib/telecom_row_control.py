"""Who maintains the public streets in each Virginia roster authority, from archived state sources.

Street maintenance decides whose permit governs work in a street: VDOT's land use permit (24VAC30-151) where
the street is in a state system, the locality's own street or excavation permit where the locality maintains it.
Maintenance is not fee ownership, an easement or a franchise; those stay separate record types.

Sources (archived in data/telecom/evidence, hash-checked by the collector):
- CTB resolution of June 24, 2025, Attachment C: every city and town receiving FY 2026 street maintenance
  payments under Va. Code 33.2-319 (cities regardless of population; towns over 3,500 and named towns).
- CTB resolution of June 24, 2025 on Arlington and Henrico: the two counties that withdrew from the secondary
  system and maintain their own roads (Va. Code 33.2-366).

Anything not named in either list is recorded as presumed VDOT maintenance, with the basis "not on the FY 2026
payment lists". That is an inference from absence and is labeled as one.
"""
import re

DISTRICTS = ('Bristol', 'Salem', 'Lynchburg', 'Richmond', 'Hampton Roads', 'Fredericksburg', 'Culpeper', 'Staunton', 'Northern Virginia')
URBAN_SOURCE = 'ctb-urban-maintenance-fy2026'
COUNTY_SOURCE = 'ctb-arlington-henrico-fy2026'
URBAN_ANCHOR = 'Payments to Cities, Certain Towns, and Warren County'
COUNTY_ANCHOR = 'Arlington and Henrico Counties have withdrawn from the secondary'
EXPECTED_URBAN = 85
FINDINGS = {
    'locality_maintained': 'Locality maintains its streets (urban maintenance payments); the locality street permit applies, plus VDOT for any state-maintained route',
    'county_maintained': 'County withdrew from the secondary system and maintains its roads; county permit applies, plus VDOT on interstate and primary routes',
    'vdot_presumed': 'VDOT presumed to maintain public roads (state secondary and primary systems); VDOT land use permit applies',
    'vdot_agency': 'State highway permit authority',
}


def pdf_lines(path):
    """Text with line breaks kept; the attachment tables are parsed line by line."""
    from pypdf import PdfReader
    return '\n'.join(page.extract_text() or '' for page in PdfReader(str(path)).pages)


def base(name):
    return re.sub(r'^(?:city|town|county) of ', '', ' '.join(name.lower().split()))


def urban_localities(text):
    """Parse Attachment C (overweight permit revenue by locality): one line per paid city or town."""
    start = text.index('PERMIT REVENUE')
    names = []
    pattern = re.compile(r'^\s*([A-Z][A-Za-z .]+?) [\d,]+(?:\.\d+)? \$[\d,]+\.\d\d \$[\d,]+\.\d\d\s*$')
    lines = [m[1].strip() for m in map(pattern.match, text[start:].splitlines()) if m]
    return lines


def resolve(lines, known):
    """Map each Attachment C line to a locality name, removing a leading VDOT district label."""
    out = []
    for line in lines:
        if 'Total' in line:
            continue
        if line.lower() in known:
            out.append(line)
            continue
        for d in DISTRICTS:
            if line.startswith(d + ' ') and line[len(d) + 1:].lower() in known:
                out.append(line[len(d) + 1:])
                break
        else:
            raise ValueError('Unmatched locality in CTB maintenance list: ' + line)
    return out


def geoids(frame, jurisdictions):
    """Census GEOID for each roster authority: county or independent-city county equivalent, or the town's place."""
    key = lambda n: re.sub(r'[^a-z ]', '', n.lower())
    idx = {}
    for j in jurisdictions:
        if j['state'] != 'VA':
            continue
        n = key(j['name'])
        if j['layer'] == 'counties':
            idx[('county' if n.endswith(' county') else 'city', re.sub(r' (?:county|city)$', '', n))] = j['geoid']
        elif j['layer'] == 'place' and n.endswith(' town'):
            idx[('town', n[:-5])] = j['geoid']
    out = {}
    for r in frame:
        if r['jurisdiction_type'] == 'state agency':
            out[r['authority_id']] = '51'
            continue
        g = idx.get((r['jurisdiction_type'], key(base(r['authority']))))
        if not g:
            raise ValueError('No Census GEOID for roster authority: ' + r['authority'])
        out[r['authority_id']] = g
    if len(set(out.values())) != len(out):
        raise ValueError('Two roster authorities share a GEOID')
    return out


def assess(frame, urban_text, county_text, sources):
    """Return {authority_id: finding row} for every roster authority."""
    if URBAN_ANCHOR not in ' '.join(urban_text.split()) or COUNTY_ANCHOR not in ' '.join(county_text.split()):
        raise ValueError('CTB maintenance resolution text changed; review before reuse')
    municipal = {}
    for r in frame:
        if r['jurisdiction_type'] in ('city', 'town'):
            municipal.setdefault(base(r['authority']), []).append(r)
    paid = resolve(urban_localities(urban_text), set(municipal))
    if len(paid) != EXPECTED_URBAN or len(set(paid)) != len(paid):
        raise ValueError(f'Expected {EXPECTED_URBAN} distinct paid localities, parsed {len(paid)}')
    paid_ids = {}
    for name in paid:
        hits = municipal[name.lower()]
        if len(hits) != 1:
            raise ValueError('Ambiguous locality name in CTB list: ' + name)
        paid_ids[hits[0]['authority_id']] = name
    usrc, csrc = sources[URBAN_SOURCE], sources[COUNTY_SOURCE]
    out = {}
    for r in frame:
        aid, kind = r['authority_id'], r['jurisdiction_type']
        if aid in paid_ids:
            finding, basis, src, locator = 'locality_maintained', 'Named in FY 2026 urban street maintenance payments', usrc, 'Attachment C, ' + paid_ids[aid]
        elif kind == 'county' and base(r['authority']) in ('arlington', 'henrico'):
            finding, basis, src, locator = 'county_maintained', 'Withdrawn from the secondary system; FY 2026 county maintenance payments', csrc, 'Resolution recitals'
        elif kind == 'state agency':
            finding, basis, src, locator = 'vdot_agency', '24VAC30-151-20 (written permission before work on VDOT property)', sources['va-authority'], '24VAC30-151-20'
        else:
            finding, basis, src, locator = 'vdot_presumed', 'Inferred: not on the FY 2026 city/town or Arlington/Henrico maintenance payment lists', usrc, 'Attachment C (absence)'
        out[aid] = dict(authority_id=aid, road_maintenance=finding, road_maintenance_summary=FINDINGS[finding], road_maintenance_basis=basis,
                        road_maintenance_evidence='inferred from absence' if finding == 'vdot_presumed' else 'named in source',
                        road_maintenance_source_url=src['url'], road_maintenance_source_sha256=src['sha256'], road_maintenance_locator=locator,
                        road_maintenance_as_of='FY 2026 (July 1, 2025 to June 30, 2026)',
                        road_maintenance_limits='Maintenance is not fee ownership, easement or franchise. Private, unaccepted and federal roads are outside this finding.')
    return out
