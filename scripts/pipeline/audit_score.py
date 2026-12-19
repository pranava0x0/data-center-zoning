"""Validate independent labels and report sample agreement without claiming national accuracy."""
import argparse
from collections import Counter
from datetime import date
import json
import math
from pathlib import Path
try:
    from .audit_sample import digest
except ImportError:
    from audit_sample import digest

METRICS = ('discovery', 'fields', 'currency')
OUTCOMES = ('pending', 'blocked', 'no_applicable_document', 'reviewed')


def measure(values):
    n = len(values)
    k = sum(values)
    if not n:
        return dict(numerator=0, denominator=0, percent=None, wilson_95=None)
    z = 1.959963984540054
    p = k / n
    center = (p + z*z/(2*n)) / (1 + z*z/n)
    radius = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / (1 + z*z/n)
    return dict(numerator=k, denominator=n, percent=round(100*p, 2),
                wilson_95=[round(100*(center-radius), 2), round(100*(center+radius), 2)])


def score(folder):
    draw = json.loads((folder / 'draw.json').read_text())
    worksheet = json.loads((folder / 'labels.json').read_text())
    if worksheet['draw_sha256'] != digest(folder / 'draw.json'):
        raise ValueError('Draw changed after worksheet creation')
    sample = {r['id']: r for r in draw['sample']}
    labels = worksheet['labels']
    if len(labels) != len(sample) or {r['sample_id'] for r in labels} != set(sample):
        raise ValueError('Labels must contain every sampled ID exactly once')
    adjudications = json.loads((folder / 'adjudications.json').read_text())
    resolved = {}
    for a in adjudications:
        if a.get('id') in resolved or not a.get('id'):
            raise ValueError('Missing or duplicate adjudication ID')
        if a.get('sample_id') not in sample or not all(a.get(k) for k in ('adjudicator', 'date', 'reason', 'decision')):
            raise ValueError('Incomplete adjudication')
        date.fromisoformat(a['date'])
        resolved[a['id']] = a
    results = {}
    for row in labels:
        sid = row['sample_id']
        outcome = row['outcome']
        if outcome not in OUTCOMES:
            raise ValueError(f'{sid}: unknown outcome')
        vals = {k: [] for k in METRICS}
        if outcome != 'pending':
            if row.get('independent_search') is not True or not all(row.get(k) for k in
                    ('searcher', 'reviewer_model_family', 'searched_at', 'search_notes')):
                raise ValueError(f'{sid}: completed searches need independent reviewer identity, date and notes')
            date.fromisoformat(row['searched_at'])
            minutes = row.get('minutes')
            if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or not math.isfinite(minutes) or minutes <= 0:
                raise ValueError(f'{sid}: positive finite review minutes required')
        if row.get('adjudication'):
            a = resolved.get(row['adjudication'])
            if not a or a['sample_id'] != sid:
                raise ValueError(f'{sid}: missing linked adjudication')
        if outcome == 'reviewed':
            if not row.get('documents') or not row.get('provisions') or not row.get('comparison_notes'):
                raise ValueError(f'{sid}: controlling documents, provisions and comparison notes required')
            for d in row['documents']:
                if not all(d.get(k) for k in ('url', 'edition', 'locator')) or not d['url'].startswith('https://'):
                    raise ValueError(f'{sid}: document URL, edition and locator required')
            for provision in row['provisions']:
                if not all(provision.get(k) for k in ('document_url', 'locator', 'quote')) or provision['document_url'] not in {d['url'] for d in row['documents']}:
                    raise ValueError(f'{sid}: each provision needs a linked document, quote and locator')
            if type(row.get('discovery')) is not bool:
                raise ValueError(f'{sid}: discovery must be true or false')
            vals['discovery'] = [row['discovery']]
            for metric in ('fields', 'currency'):
                checks = row.get(metric)
                if not isinstance(checks, list) or not checks:
                    raise ValueError(f'{sid}: {metric} comparisons required')
                keys = set()
                for c in checks:
                    if not c.get('key') or c['key'] in keys or 'expected' not in c or 'observed' not in c:
                        raise ValueError(f'{sid}: unique comparison keys with expected and observed required')
                    if c['expected'] is None or c['expected'] == '':
                        raise ValueError(f'{sid}: unknown hand label cannot be scored')
                    keys.add(c['key'])
                    vals[metric].append(type(c['expected']) is type(c['observed']) and c['expected'] == c['observed'])
        elif any(row.get(k) is not None for k in METRICS):
            raise ValueError(f'{sid}: pending, blocked and no-document entries must leave scores null')
        results[sid] = vals
    def summarize(ids):
        return {metric: measure([v for sid in ids for v in results[sid][metric]]) for metric in METRICS}
    strata = []
    for s in draw['strata']:
        ids = [sid for sid, r in sample.items() if r['stratum'] == s['stratum']]
        strata.append(dict(s, outcomes=dict(Counter(r['outcome'] for r in labels if r['sample_id'] in ids)), metrics=summarize(ids)))
    return dict(schema_version=1, draw_id=draw['draw_id'], draw_sha256=worksheet['draw_sha256'],
                labels_sha256=digest(folder / 'labels.json'), adjudications_sha256=digest(folder / 'adjudications.json'),
                sample_size=len(sample), review_dates=sorted({r['searched_at'] for r in labels if r['outcome'] != 'pending'}), outcomes=dict(Counter(r['outcome'] for r in labels)),
                review_minutes=sum(r.get('minutes') or 0 for r in labels if r['outcome'] != 'pending'),
                metrics=summarize(sample), strata=strata,
                limits='Unweighted agreement within the reviewed sample, not national precision or recall. Discovery denominator: reviewed jurisdictions with applicable documents. Fields and currency: explicit comparisons, clustered within jurisdictions. Wilson intervals are descriptive and do not adjust for clustering or unequal selection. Blocked, pending and no-applicable-document searches are reported separately; a no-document search is not proof of absence.')


def write_report(folder, out):
    result = score(folder)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + '\n')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    r = write_report(a.folder, a.out)
    print(f"Audit {r['draw_id']}: {r['outcomes']}; {r['metrics']}")


if __name__ == '__main__':
    main()
