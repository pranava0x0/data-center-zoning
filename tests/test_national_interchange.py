"""Cross-area reconciliation and the pinned upstream interchange contract."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
from pipeline.national_research_status import build
from pipeline.export_compass_contract import export
from lib.outlying import authority_reviews


class NationalInterchange(unittest.TestCase):
    def test_all_56_areas_are_reconciled_without_false_completion(self):
        result = build()
        self.assertEqual(result['area_count'], 56)
        self.assertEqual(len({r['state'] for r in result['jurisdictions']}), 56)
        by_state = {r['state']: r for r in result['jurisdictions']}
        self.assertTrue({'AS','GU','MP','PR','VI','DC'} <= by_state.keys())
        self.assertEqual(result['exhaustive_area_count'], 0)
        self.assertTrue(all(not r['exhaustive'] and r['remaining'] for r in by_state.values()))
        self.assertEqual(by_state['MP']['permit_research'], 'bounded discovery reviewed; no verified event series')
        mp = by_state['MP']['permit_discovery']
        self.assertEqual((mp['notice_documents'], mp['notice_pages']), (111, 116))
        self.assertEqual((mp['initially_text_poor_pages'], mp['ocr_screened_pages']), (19, 19))
        self.assertEqual((mp['gis_layers'], mp['gis_rows'], mp['gis_described_rows']), (2, 260, 256))
        self.assertEqual(by_state['MP']['history_events'], 0)
        self.assertTrue(all(by_state[s]['telecom_research']=='not established' for s in ['AS','GU','PR']))
        self.assertTrue(all(by_state[s]['telecom_research']=='partial' for s in ['MP','VI']))
        self.assertTrue(all(sum(r['telecom_core_statuses'].values()) == 5 for r in by_state.values()))
        self.assertEqual(by_state['GU']['telecom_core_statuses']['blocked'], 1)
        outlying = result['supplementary_frames']['outlying_islands']
        self.assertEqual(len(outlying), 9)
        self.assertTrue(all(not x['authority_review']['exhaustive'] for x in outlying))
        self.assertTrue(all(x['authority_review']['independent_review'] == 'pending' for x in outlying))

    def test_outlying_review_rejects_tampered_source_text(self):
        reviewed = authority_reviews(R)
        self.assertIn('Air Force', reviewed['UM-Johnston']['note'])
        self.assertIn('2025', reviewed['UM-Wake']['note'])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(R/'data/research/outlying', root/'data/research/outlying')
            (root/'data/national').mkdir(parents=True)
            shutil.copyfile(R/'data/national/outlying.json', root/'data/national/outlying.json')
            (root/'data/research/outlying/2026-12-19/baker-island.txt').write_text('altered capture')
            with self.assertRaisesRegex(ValueError, 'Outlying text hash mismatch'):
                authority_reviews(root)

    def test_upstream_contract_and_fairfax_roundtrip(self):
        result = export()
        self.assertEqual(result['contract_tag'], 'v0.34.0')
        outputs = [(b, r, b['sidecars'][i]) for b in result['bundles'] for i, r in enumerate(b['payload']['outputs'])]
        fx = [(r, sidecar) for _,r,sidecar in outputs if 'va-fx-setback' in sidecar['rule_ids']]
        self.assertEqual({(r['feature'],r['value'],r['units']) for r,_ in fx},
                         {('setback - residential',200,'feet'),('setback for mechanical equipment',300,'feet')})
        self.assertTrue(all(s['review_status']=='candidate_requires_independent_review' for _,_,s in outputs))
        aurora = [(r,s) for b,r,s in outputs if b['jurisdiction']['name']=='Aurora']
        self.assertEqual(len(aurora), 1)
        row, sidecar = aurora[0]
        self.assertEqual((row['feature'],row['value'],row['units']), ('setback for mechanical equipment',1500,'feet'))
        self.assertEqual({a['value'] for a in sidecar['alternatives']}, {1000,1500})
        self.assertIn('Roof-mounted chillers', row['ordinance_text'])
        self.assertIn('ground-mounted chillers', row['ordinance_text'])
        self.assertIn('subsequent', row['ordinance_text'])
        self.assertTrue(all(s['excerpt_review']=='author_reviewed_independent_review_pending' for _,_,s in outputs))
        self.assertTrue(all(len(r['ordinance_text']) > 100 for _,r,_ in outputs))
        self.assertTrue(all(b['jurisdiction']['level'] not in ('state','federal') for b,_,_ in outputs))
        # GFA triggers must never become maximum building sizes; study radii must never become setbacks.
        ids = {rid for _,_,s in outputs for rid in s['rule_ids']}
        self.assertNotIn('va-fx-commercial-gfa',ids)
        self.assertNotIn('va-va-sound',ids)
        self.assertTrue(all('comparator' in s and s['source_sha256'] for _,_,s in outputs))
        first = (R / 'output/compass/data-center-interchange.json').read_bytes()
        self.assertEqual(export(), result)
        self.assertEqual(first, (R / 'output/compass/data-center-interchange.json').read_bytes())

    def test_changed_contract_is_rejected_before_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(R/'data/compass_contract',root/'data/compass_contract')
            (root/'data/compass_contract/data_centers_schema.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'Pinned COMPASS contract changed'):
                export(root)

    def test_missing_operative_excerpt_is_rejected_before_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(R/'data/compass_contract', root/'data/compass_contract')
            (root/'output').mkdir()
            shutil.copyfile(R/'output/rules.json', root/'output/rules.json')
            path = root/'data/compass_contract/excerpt_reviews.json'
            excerpts = json.loads(path.read_text())
            excerpts.pop('il-aurora-roof-chiller-setback')
            path.write_text(json.dumps(excerpts))
            with self.assertRaisesRegex(ValueError, 'Missing reviewed COMPASS excerpt'):
                export(root)
