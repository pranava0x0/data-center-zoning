"""Freeze an audit draw before independent review; never replace an existing draw."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path

R = Path(__file__).resolve().parents[2]
INPUTS = ['data/national/jurisdictions.csv', 'output/national_jurisdiction_checks.csv',
          'data/national/hotspots.csv', 'data/national/government_units.csv',
          'data/national/tribal_site_checks.json']


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def frame(root=R):
    checks = {(x['layer'], x['geoid']): x for x in read(root / INPUTS[1])}
    markers = {x['geoid']: int(x['markers']) for x in read(root / INPUTS[2]) if x['geoid']}
    positive = sorted(markers.values())
    cuts = [positive[(len(positive) - 1) * i // 3] for i in (1, 2)] if positive else [0, 0]
    rows = []
    types = {'counties': 'county', 'place': 'municipality', 'cousubs': 'township'}
    for x in read(root / INPUTS[0]):
        if x['layer'] not in types or x['funcstat'] not in ('A', 'B', 'C'):
            continue
        c = checks[(x['layer'], x['geoid'])]
        m = markers.get(x['geoid'])
        band = 'unmapped' if m is None else ['low', 'middle', 'high'][sum(m > k for k in cuts)]
        rows.append(dict(id='geo:' + x['layer'] + ':' + x['geoid'], state=x['state'],
                         name=x['name'], government_type=types[x['layer']], geoid=x['geoid'],
                         url=c['url'], coverage=c['result'], marker_band=band, markers=m,
                         frame_kind='geography'))
    # Supplementary panels are not joined to geographic rows by name or proximity.
    for x in read(root / INPUTS[3]):
        if x['class_name'] != 'Special District':
            continue
        rows.append(dict(id='government:' + (x['government_id'] or hashlib.sha256((x['state'] + ':' + x['name']).encode()).hexdigest()[:20]), state=x['state'], name=x['name'],
                         government_type='special district', geoid=None, url=x['site'],
                         coverage='Authority and discovery not established', marker_band='unmapped',
                         markers=None, frame_kind='government roster'))
    for x in json.loads((root / INPUTS[4]).read_text()):
        rows.append(dict(id='tribal:' + x['id'], state=None, name=x['name'], government_type='tribal',
                         geoid=None, url=x.get('site') or x['url'], coverage=x['result'],
                         marker_band='unmapped', markers=None, frame_kind='tribal government'))
    for x in rows:
        x['stratum'] = ' | '.join(x[k] for k in ('government_type', 'marker_band', 'coverage'))
    if len(rows) != len({x['id'] for x in rows}):
        raise ValueError('Duplicate frame identifiers')
    return rows, cuts


def draw(rows, size, seed):
    groups = defaultdict(list)
    for x in rows:
        groups[x['stratum']].append(x)
    if not len(groups) <= size <= len(rows):
        raise ValueError(f'Size must be between {len(groups)} (one per stratum) and {len(rows)}')
    # Equal allocation over nonempty strata, census of tiny strata. Hash ranking is
    # stable across Python releases and independent of source row order.
    rank = lambda value: hashlib.sha256(f'{seed}:{value}'.encode()).hexdigest()
    keys = sorted(groups, key=rank)
    for key in keys:
        groups[key].sort(key=lambda x: rank(x['id']))
    selected = []
    while len(selected) < size:
        for key in keys:
            if groups[key] and len(selected) < size:
                selected.append(groups[key].pop(0))
    population = defaultdict(int)
    counts = defaultdict(int)
    for x in rows:
        population[x['stratum']] += 1
    for x in selected:
        counts[x['stratum']] += 1
    return dict(seed=seed, size=size, frame_size=len(rows),
                allocation='equal round-robin across nonempty strata; SHA-256 ranking',
                strata=[dict(stratum=k, population=population[k], sampled=counts[k]) for k in sorted(population)],
                sample=sorted(selected, key=lambda x: x['id']))


def freeze(out, size=150, seed=20261218, root=R):
    rows, cuts = frame(root)
    result = draw(rows, size, seed)
    result.update(schema_version=1, draw_id=out.name, marker_tercile_cutoffs=cuts,
                  inputs={p: digest(root / p) for p in INPUTS},
                  limits='Geographic panel: active county, place and township geographies only. Special-district and tribal roster panels may overlap geography and do not establish zoning authority. Unmapped markers mean unknown, not zero. Unequal inclusion probabilities; pooled scores describe the sample only.')
    out.mkdir(parents=True, exist_ok=False)
    (out / 'draw.json').write_text(json.dumps(result, indent=2) + '\n')
    # Blind search worksheet omits the atlas coverage and marker strata.
    labels = dict(draw_sha256=digest(out / 'draw.json'), labels=[dict(
        sample_id=x['id'], name=x['name'], state=x['state'], starting_url=x['url'],
        searcher=None, reviewer_model_family=None, independent_search=None,
        searched_at=None, minutes=None, search_notes=None, documents=[], provisions=[],
        outcome='pending', discovery=None, fields=None, currency=None,
        comparison_notes=None, adjudication=None) for x in result['sample']])
    (out / 'labels.json').write_text(json.dumps(labels, indent=2) + '\n')
    (out / 'adjudications.json').write_text('[]\n')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--size', type=int, default=150)
    p.add_argument('--seed', type=int, default=20261218)
    a = p.parse_args()
    result = freeze(a.out, a.size, a.seed)
    print(f"Frozen {result['size']}/{result['frame_size']} entries across {len(result['strata'])} strata: {a.out}")


if __name__ == '__main__':
    main()
