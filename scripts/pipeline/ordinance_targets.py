"""Freeze the ordinance-coverage denominator: jurisdictions where mapped data center markers concentrate.

A target is a government that could adopt a data center zoning rule: a county, an incorporated place or a
governing township. Statistical places are excluded because they do not legislate; their markers are still
counted in the county layer. Targets are, per layer, the smallest set of jurisdictions holding 80 percent of
that layer's PNNL markers, plus every locality in the local follow-up queue.

Writes data/ordinance/targets.csv once (``--freeze``). The build never rewrites it, so coverage is always stated
against a dated, committed list: "N of M target jurisdictions", never a row count.
"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # scripts/ on the import path
import argparse, csv
import lib.discovery as c

R = c.R
D = R / 'data/national'
TARGETS = R / 'data/ordinance/targets.csv'
SHARE = 0.8
LAYERS = {'Reported county': 'county', 'place': 'place', 'cousubs': 'township'}
CUTOFF = '2026-11-29'
FIELDS = 'target_id state layer name geoid markers rank_in_layer basis cutoff'.split()


def read(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def build_targets():
    counties = {(j['state'], j['name']): j['geoid'] for j in read(D / 'jurisdictions.csv') if j['layer'] == 'counties'}
    hot = read(D / 'hotspots.csv')
    out = {}
    for source_layer, layer in LAYERS.items():
        rows = sorted((r for r in hot if r['layer'] == source_layer), key=lambda r: (-int(r['markers']), r['state'], r['name']))
        total, running = sum(int(r['markers']) for r in rows), 0
        for r in rows:
            if running >= SHARE * total:
                break
            running += int(r['markers'])
            geoid = r['geoid'] or counties[(r['state'], r['name'])]
            out[geoid] = dict(state=r['state'], layer=layer, name=r['name'], geoid=geoid, markers=int(r['markers']), rank_in_layer=int(r['rank_in_layer']), basis=f'top {int(SHARE*100)}% of {layer} markers')
    for r in read(c.OUT / 'priority_local_backlog.csv'):
        layer = LAYERS[r['group']]
        if r['geoid'] in out:
            out[r['geoid']]['basis'] += '; local follow-up queue'
        else:
            out[r['geoid']] = dict(state=r['state'], layer=layer, name=r['location'], geoid=r['geoid'], markers=int(r['facility_markers'] or 0), rank_in_layer='', basis='local follow-up queue')
    rows = sorted(out.values(), key=lambda r: (-r['markers'], r['state'], r['name']))
    for r in rows:
        r['target_id'] = f"{r['state'].lower()}-{r['layer']}-{r['geoid']}"
        r['cutoff'] = CUTOFF
    return rows


def load():
    if not TARGETS.exists():
        raise SystemExit('Missing data/ordinance/targets.csv; run scripts/pipeline/ordinance_targets.py --freeze')
    return read(TARGETS)


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('--freeze', action='store_true', help='Write the target list. Refuses to overwrite an existing list.')
    args = a.parse_args()
    rows = build_targets()
    if args.freeze:
        if TARGETS.exists():
            raise SystemExit('targets.csv exists; a new denominator needs a new cutoff and a reviewed diff')
        TARGETS.parent.mkdir(parents=True, exist_ok=True)
        with TARGETS.open('w', newline='') as f:
            w = csv.DictWriter(f, FIELDS)
            w.writeheader()
            w.writerows(rows)
    from collections import Counter
    print(len(rows), 'targets;', dict(Counter(r['layer'] for r in rows)), 'top states', Counter(r['state'] for r in rows).most_common(8))
