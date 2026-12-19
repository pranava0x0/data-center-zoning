"""Reconcile the 56-area research frame without mistaking geographic presence for exhaustive research."""
import csv
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.outlying import REVIEW as OUTLYING_REVIEW, authority_reviews

R = Path(__file__).resolve().parents[2]


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def build(root=R):
    areas = read(root / 'data/national/priority.csv')
    expected = {r['state'] for r in areas}
    if len(expected) != 56 or not {'DC', 'AS', 'GU', 'MP', 'PR', 'VI'} <= expected:
        raise ValueError('National frame must contain 50 states, DC and five inhabited territories')
    geographies = read(root / 'data/national/jurisdictions.csv')
    governments = read(root / 'data/national/government_units.csv')
    targets = read(root / 'output/ordinance/target_coverage.csv')
    rules = json.loads((root / 'output/rules.json').read_text())
    history = read(root / 'output/permit_history.csv')
    telecom = json.loads((root / 'output/telecom/release.json').read_text())['provisions']
    telecom_scope = json.loads((root / 'output/telecom/state_scope.json').read_text())
    territorial_notices = json.loads((root / 'data/history/territories/territorial_review.json').read_text())
    territorial_checks = json.loads((root / 'data/national/territory_history_checks.json').read_text())
    def count(rows, condition=lambda x: True):
        return Counter(r['state'] for r in rows if condition(r))
    geo = count(geographies)
    gov = count(governments)
    local = count(rules, lambda r: r['level'] not in ('state', 'federal') and r['check'] in ('snapshot_match', 'visual_source_check'))
    hist = count(history)
    tc = count(telecom, lambda r: r['publication_status'] == 'published')
    held = count(rules, lambda r: r['check'] not in ('snapshot_match', 'visual_source_check'))
    rows = []
    for area in areas:
        state = area['state']
        own = [r for r in targets if r['state'] == state]
        notices = territorial_notices.get(state, {}).get('linked_pdf_or_notice_documents', [])
        layers = [r for r in territorial_checks if r['state'] == state and 'described_rows' in r]
        discovery = dict(notice_documents=len(notices), notice_pages=sum(r.get('pages', 0) for r in notices),
                         notice_errors=sum('error' in r for r in notices),
                         initially_text_poor_pages=sum(len(r.get('text_poor_pages', [])) for r in notices),
                         ocr_screened_pages=sum(len(r.get('ocr_review', {}).get('pages', [])) for r in notices),
                         gis_layers=len(layers), gis_rows=sum(r['rows'] for r in layers),
                         gis_described_rows=sum(r['described_rows'] for r in layers),
                         scope='Frozen linked notice texts and disclosed GIS descriptions only; not a complete permit ledger or a legal absence finding.') if notices or layers else None
        rows.append(dict(state=state, name=area['name'], geographic_entries=geo[state], government_roster_entries=gov[state],
                         published_local_provisions=local[state], held_provisions=held[state], history_events=hist[state],
                         published_telecom_requirements=tc[state], priority_targets=len(own),
                         telecom_core_statuses=dict(Counter(c['status'] for c in telecom_scope['cells'] if c['state'] == state and c['priority'] == 'core')),
                         priority_statuses=dict(Counter(x['status'] for x in own)), exhaustive=False,
                         ordinance_research='partial', permit_research='partial' if hist[state] else 'bounded discovery reviewed; no verified event series' if discovery else 'no reviewed history series',
                         permit_discovery=discovery,
                         telecom_research='partial' if tc[state] else 'not established',
                         remaining=['Inventory all applicable authorities and source editions', 'Review local codes and amendment histories',
                                    'Search permit registers with documented date bounds', 'Resolve blocked sources and held claims',
                                    'Independently validate findings and apparent negatives']))
    result = dict(schema_version=1, area_count=len(rows), exhaustive_area_count=0,
                  definition='Exhaustive requires a bounded, reviewed authority and source inventory, all applicable local instruments and registers through a stated cutoff, documented retrieval gaps, and independent review. Existing evidence counts do not establish that standard.',
                  frame_limits='Geographies and government rosters overlap. Government counts include special and school districts whose ordinance authority is not established. Counts are entries, not distinct zoning authorities. Tribal governments have a separate national frame.',
                  sources=['data/national/priority.csv', 'data/national/jurisdictions.csv', 'data/national/government_units.csv',
                           'output/ordinance/target_coverage.csv', 'output/rules.json', 'output/permit_history.csv', 'output/telecom/release.json', 'output/telecom/state_scope.json',
                           'data/history/territories/territorial_review.json', 'data/national/territory_history_checks.json'],
                  jurisdictions=rows)
    outlying = root / 'data/national/outlying.json'
    tribal = root / 'data/national/tribal_governments.json'
    outlying_reviews = authority_reviews(root)
    result['sources'].extend(['data/national/outlying.json', str(OUTLYING_REVIEW)])
    result['supplementary_frames'] = dict(
        outlying_islands=[dict(x, research_status='exhaustive research not established', authority_review=outlying_reviews[x['id']]) for x in json.loads(outlying.read_text())] if outlying.exists() else [],
        tribal_governments=len(json.loads(tribal.read_text())) if tribal.exists() else None,
        scope='These supplementary frames are outside the 56 state/DC/inhabited-territory entries. No exhaustive research claim is made for them.')
    replay_path = root / 'output/jurisdiction_checks.json'
    if replay_path.exists():
        replay = json.loads(replay_path.read_text())
        replayed = {r['jurisdiction'] for r in replay['results']}
        result['history_replay'] = dict(registered_jurisdictions=len(replayed), passing_jurisdictions=sum(r['ok'] for r in replay['results']), missing_jurisdictions=sorted(expected - replayed), archive_receipts_ok=replay['archive_receipts_ok'], meaning='Deterministic cache replay only; not exhaustive research or a live refresh.')
    out = root / 'output/research';out.mkdir(parents=True, exist_ok=True)
    (out / 'national-status.json').write_text(json.dumps(result, indent=2) + '\n')
    # Preserve every priority target and its actual disposition as the first bounded work queue.
    (out / 'priority-targets.csv').write_bytes((root / 'output/ordinance/target_coverage.csv').read_bytes())
    print(f'Research reconciliation: {len(rows)} areas; 0 established exhaustive; {len(targets)} priority targets')
    return result


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-exhaustive', action='store_true')
    args = parser.parse_args()
    result = build()
    if args.require_exhaustive and result['exhaustive_area_count'] != result['area_count']:
        raise SystemExit('Exhaustive-research gate failed: 0/56 areas established exhaustive. See output/research/national-status.json.')
