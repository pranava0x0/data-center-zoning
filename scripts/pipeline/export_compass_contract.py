"""Export a bounded, schema-validated COMPASS data-center interchange candidate.

This is an adapter for reviewed numeric thresholds, not an NLR ingestion certification or independent review.
Unmapped legal concepts stay in the review queue rather than receiving guessed upstream labels.
"""
import hashlib
import json
from pathlib import Path
from collections import defaultdict
import jsonschema

R = Path(__file__).resolve().parents[2]
# Explicit metric crosswalk. Size triggers, study radii and general permit thresholds are intentionally absent.
CROSSWALK = {
 'building_residential_setback': ('setback - residential', 'max'),
 'equipment_residential_setback': ('setback for mechanical equipment', 'max'),
 'residential_setback': ('setback - residential', 'max'),
 'residential separation': ('setback - residential', 'max'),
 'residential setback': ('setback - residential', 'max'),
 'ground-mounted chiller setback': ('setback for mechanical equipment', 'max'),
 'roof-mounted chiller setback': ('setback for mechanical equipment', 'max'),
 'minimum_data_center_lot': ('minimum lot size', 'max'),
 'minimum lot area': ('minimum lot size', 'max'),
 'boundary sound level': ('noise', 'min'),
}
UNITS = {'ft': 'feet', 'feet': 'feet', 'acre': 'acres', 'acres': 'acres', 'dBA': 'dBA'}


def export(root=R):
    directory = root / 'data/compass_contract'
    manifest = json.loads((directory / 'manifest.json').read_text())
    for f in manifest['files']:
        if hashlib.sha256((directory / f['path']).read_bytes()).hexdigest() != f['sha256']:
            raise ValueError('Pinned COMPASS contract changed: ' + f['path'])
    schema = json.loads((directory / 'data_centers_schema.json').read_text())
    validator = jsonschema.Draft202012Validator(schema)
    excerpt_path = directory / 'excerpt_reviews.json'
    excerpts = json.loads(excerpt_path.read_text()) if excerpt_path.exists() else {}
    rules = json.loads((root / 'output/rules.json').read_text())
    grouped = defaultdict(list)
    queue = []
    for r in rules:
        reason = None
        if r['check'] not in ('snapshot_match', 'visual_source_check'):reason = 'held evidence'
        elif r['document_status'] != 'adopted':reason = 'not adopted text'
        elif r['level'] in ('state', 'federal', 'regional', 'tribal'):reason = 'outside local data-center adapter'
        elif r['scope_class'] != 'data_center_specific':reason = 'not explicitly data-center-specific'
        elif not r.get('thresholds'):reason = 'qualitative or not numerically coded; crosswalk review needed'
        if reason:
            queue.append(dict(rule_id=r['id'], reason=reason));continue
        for i, t in enumerate(r['thresholds']):
            mapping = CROSSWALK.get(t['metric'])
            if not mapping or t['unit'] not in UNITS or type(t['value']) not in (int, float):
                queue.append(dict(rule_id=r['id'], threshold_index=i, reason='unmapped metric, unit or value'));continue
            feature, selection = mapping
            # Do not collapse separate local authorities sharing a county GEOID.
            key = (r['state'], r['level'], r['jurisdiction'], r.get('map_geoid'), r['url'])
            grouped[key].append((r, t, feature, selection))
    bundles = []
    for key, candidates in sorted(grouped.items(), key=lambda x: str(x[0])):
        by_feature = defaultdict(list)
        for item in candidates:by_feature[item[2]].append(item)
        outputs, sidecars = [], []
        for feature, items in sorted(by_feature.items()):
            # Mixed units cannot be ranked without conversion, which this adapter never performs.
            units = {UNITS[t['unit']] for _, t, _, _ in items}
            if len(units) != 1:raise ValueError('Mixed units for ' + feature)
            choose = max if items[0][3] == 'max' else min
            selected = choose(items, key=lambda item: item[1]['value'])
            r, t, _, _ = selected
            reviewed_excerpts = []
            for rule, _, _, _ in items:
                review = excerpts.get(rule['id'])
                if not review:
                    raise ValueError('Missing reviewed COMPASS excerpt: ' + rule['id'])
                if review:
                    if review['source_sha256'] != rule['sha256'] or review['source_url'] != rule['url']:
                        raise ValueError('COMPASS excerpt source drift: ' + rule['id'])
                    if hashlib.sha256(review['ordinance_text'].encode()).hexdigest() != review['excerpt_sha256']:
                        raise ValueError('COMPASS excerpt text drift: ' + rule['id'])
                    if review['ordinance_text'] not in reviewed_excerpts:
                        reviewed_excerpts.append(review['ordinance_text'])
            alternatives = [dict(rule_id=x['id'], metric=y['metric'], value=y['value'], unit=y['unit'],
                                 comparator=y['operator'], condition=y['context']) for x, y, _, _ in items]
            outputs.append(dict(feature=feature, data_center_type=None, value=t['value'], units=UNITS[t['unit']],
                                section=r['locator'], summary=r['summary'] + ' Conditions: ' + t['context'] +
                                ' All coded alternatives: ' + json.dumps(alternatives, ensure_ascii=False),
                                ordinance_text='\n\n'.join(reviewed_excerpts) if reviewed_excerpts else r['evidence'], explanation='Deterministic crosswalk of reviewed thresholds; the most restrictive coded value is selected and conditions retained. The source excerpt and feature interpretation require independent COMPASS review.'))
            sidecars.append(dict(output_index=len(outputs)-1, rule_ids=sorted({x['id'] for x, _, _, _ in items}),
                                 source_url=r['url'], source_sha256=r['sha256'], alternatives=alternatives,
                                 comparator=t['operator'], document_status=r['document_status'],
                                 scope_class=r['scope_class'], review_status='candidate_requires_independent_review',
                                 excerpt_review='author_reviewed_independent_review_pending' if reviewed_excerpts else 'short_atlas_anchor_only',
                                 excerpt_pages=sorted({page for x, _, _, _ in items for page in excerpts.get(x['id'], {}).get('pdf_pages', [])}),
                                 excerpt_limit='Selected operative clauses and exceptions reviewed by the author; independent completeness review remains pending.' if reviewed_excerpts else 'Atlas evidence may be a short passage rather than the complete excerpt requested by COMPASS.'))
        payload = dict(outputs=outputs, extraction_notes='Atlas numeric subset only; unmapped, state/general, qualitative and held records are excluded. Schema-valid candidate with selected operative clauses reviewed by the author; independent semantic and excerpt-completeness review remain required.')
        validator.validate(payload)
        bundles.append(dict(jurisdiction=dict(state=key[0], level=key[1], name=key[2], geoid=key[3]),
                            payload=payload, sidecars=sidecars))
    result = dict(contract_tag=manifest['tag'], schema_version=schema['version'],
                  compatibility='Validated against the tagged upstream JSON schema. The actual upstream structured-data finalizer is tested separately in output/research/compass-upstream-smoke.json. LLM extraction and hosted viewer ingestion are not tested.',
                  source_rule_count=len(rules), exported_outputs=sum(len(b['payload']['outputs']) for b in bundles),
                  bundles=bundles, review_queue=queue)
    out = root / 'output/compass';out.mkdir(parents=True, exist_ok=True)
    (out / 'data-center-interchange.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    (out / 'metric-crosswalk.json').write_text(json.dumps(CROSSWALK, indent=2) + '\n')
    print(f'COMPASS {manifest["tag"]}: {result["exported_outputs"]} schema-valid candidate outputs in {len(bundles)} bundles; {len(queue)} review items')
    return result


if __name__ == '__main__':
    export()
