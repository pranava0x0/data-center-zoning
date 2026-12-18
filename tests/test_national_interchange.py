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


class NationalInterchange(unittest.TestCase):
    def test_all_56_areas_are_reconciled_without_false_completion(self):
        result = build()
        self.assertEqual(result['area_count'], 56)
        self.assertEqual(len({r['state'] for r in result['jurisdictions']}), 56)
        by_state = {r['state']: r for r in result['jurisdictions']}
        self.assertTrue({'AS','GU','MP','PR','VI','DC'} <= by_state.keys())
        self.assertEqual(result['exhaustive_area_count'], 0)
        self.assertTrue(all(not r['exhaustive'] and r['remaining'] for r in by_state.values()))
        self.assertEqual(by_state['MP']['permit_research'], 'no reviewed history series')
        self.assertTrue(all(by_state[s]['telecom_research']=='not established' for s in ['AS','GU','PR']))
        self.assertTrue(all(by_state[s]['telecom_research']=='partial' for s in ['MP','VI']))
        self.assertTrue(all(sum(r['telecom_core_statuses'].values()) == 5 for r in by_state.values()))
        self.assertEqual(by_state['GU']['telecom_core_statuses']['blocked'], 1)

    def test_upstream_contract_and_fairfax_roundtrip(self):
        result = export()
        self.assertEqual(result['contract_tag'], 'v0.34.0')
        outputs = [(b, r, b['sidecars'][i]) for b in result['bundles'] for i, r in enumerate(b['payload']['outputs'])]
        fx = [(r, sidecar) for _,r,sidecar in outputs if 'va-fx-setback' in sidecar['rule_ids']]
        self.assertEqual({(r['feature'],r['value'],r['units']) for r,_ in fx},
                         {('setback - residential',200,'feet'),('setback for mechanical equipment',300,'feet')})
        self.assertTrue(all(s['review_status']=='candidate_requires_independent_review' for _,_,s in outputs))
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
