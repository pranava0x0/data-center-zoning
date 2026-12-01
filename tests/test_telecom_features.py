import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('telecom_row', ROOT / 'scripts/collectors/virginia/statewide/telecom_right_of_way.py')
tr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tr)


def row(**k):
    p = dict(title='', category='', summary='', evidence='', scope_class='general')
    p.update(k)
    return p


class FeatureRules(unittest.TestCase):
    def test_document_attachment_is_not_a_pole_attachment(self):
        self.assertNotEqual(tr.feature_for(row(title='Telecommunications policy', summary='The policy is Attachment 1 to the ordinance.'))['feature'], 'pole_attachment')
        self.assertEqual(tr.feature_for(row(title='Overhead work', evidence='Facilities may attach to existing utility poles with a permit.'))['feature'], 'pole_attachment')

    def test_feet_is_not_a_fee(self):
        p = row(title='Open-cut restoration: repave 10 feet each side', category='Restoration', evidence='Replacing all disturbed street markings.')
        self.assertEqual(tr.feature_for(p)['feature'], 'restoration')
        self.assertEqual(tr.feature_for(row(title='Lead time for projects of 50 feet or more'))['feature'], 'permit_required')

    def test_fee_and_plural_still_match(self):
        self.assertEqual(tr.feature_for(row(title='Schedule of fees'))['feature'], 'permit_fee')
        self.assertEqual(tr.feature_for(row(title='Permit fee', evidence='a fee of $100'))['feature_value'], 100.0)

    def test_stem_terms_match_inflections(self):
        self.assertEqual(tr.feature_for(row(summary='The permittee must indemnify the city.'))['feature'], 'insurance')
        self.assertEqual(tr.feature_for(row(summary='Coverage area of the service.'))['feature'], 'permit_required')

    def test_requirement_text_beats_a_combined_category(self):
        p = row(title='ROW permit insurance of $2,000,000', category='Bonds and insurance', summary='A certificate of insurance naming the Town.',
                evidence='coverage in the amount of $2,000,000')
        f = tr.feature_for(p)
        self.assertEqual((f['feature'], f['feature_value']), ('insurance', None))

    def test_category_beats_only_the_generic_permit_default(self):
        self.assertEqual(tr.feature_for(row(title='Fiber permits require a tracer wire', category='Pole and conduit access'))['feature'], 'dig_once')
        self.assertEqual(tr.feature_for(row(title='Work in the street', category='Other'))['feature'], 'permit_required')

    def test_within_a_place_is_not_a_decision_deadline(self):
        self.assertEqual(tr.feature_for(row(title='Council approval to place public utilities in public streets',
                                            summary='Utilities placed within public streets need Council approval.'))['feature'], 'permit_required')
        self.assertEqual(tr.feature_for(row(summary='A provider must relocate facilities within fifteen days after written city notice.'))['feature'], 'notice')
        self.assertEqual(tr.feature_for(row(summary='Notice at least 72 hours before excavation; Class B with Town approval.'))['feature'], 'notice')

    def test_review_period_is_a_decision_deadline(self):
        self.assertEqual(tr.feature_for(row(summary='Complete applications are reviewed within five business days.'))['feature'], 'decision_time')
        self.assertEqual(tr.feature_for(row(summary='Within 30 days the city must approve or deny the application.', evidence='within 30 days'))['feature_value'], 30.0)

    def test_rate_or_example_amount_sets_no_value(self):
        rate = tr.feature_for(row(title='Additive fee', evidence='Additive Fee- (example $10 per each 100 linear feet of underground parallel utility)'))
        self.assertEqual((rate['feature'], rate['feature_value'], rate['feature_units'], rate['feature_value_type']), ('permit_fee', None, None, 'qualitative'))
        self.assertIsNone(tr.feature_for(row(title='Permit fee', evidence='are $25.00 per individual permitted activity'))['feature_value'])
        self.assertIsNone(tr.feature_for(row(title='Permit fee', evidence='for example, a $50 fee'))['feature_value'])
        flat = tr.feature_for(row(title='Permit fee', evidence='The application fee for an excavation permit is $100.'))
        self.assertEqual((flat['feature_value'], flat['feature_units']), (100.0, 'USD'))
        line = tr.feature_for(row(title='Right-of-way use fee', evidence='Right of Way Use Fee $1.05 per access line'))
        self.assertEqual((line['feature_value'], line['feature_units']), (1.05, 'USD per access line'))

    def test_absence_statement_is_not_a_requirement(self):
        p = row(title='Engineering administers right-of-way usage permits', category='ROW occupancy',
                summary='The Engineering Department administers ROW usage permits; no fee, bond or telecom rule is stated.')
        self.assertEqual(tr.feature_for(p)['feature'], 'permit_required')
        self.assertEqual(tr.feature_for(row(summary='The page states no bond or insurance rule.'))['feature'], 'permit_required')
        self.assertEqual(tr.feature_for(row(summary='The page does not establish a separate lane-closure permit.'))['feature'], 'permit_required')

    def test_prohibition_and_condition_still_classify(self):
        self.assertEqual(tr.feature_for(row(summary='A municipality may not require a bond from certificated providers.'))['feature'], 'bond')
        self.assertEqual(tr.feature_for(row(summary='No work without a franchise.'))['feature'], 'franchise')
        self.assertEqual(tr.feature_for(row(summary='Pavement must be restored no later than 14 days after the repair.'))['feature'], 'restoration')

    def test_underground_work_is_not_a_cover_rule(self):
        self.assertEqual(tr.feature_for(row(title='Right-of-way permit for all excavations', category='Excavation',
                                            summary='A permit is required except utility pole replacements and for underground utility connections.'))['feature'], 'permit_required')
        self.assertEqual(tr.feature_for(row(summary='Fiber may be required to be in conduit and may not be direct buried.'))['feature'], 'dig_once')
        self.assertEqual(tr.feature_for(row(summary='The definition covers telecommunications providers.'))['feature'], 'permit_required')

    def test_depth_or_cover_wording_is_a_cover_rule(self):
        self.assertEqual(tr.feature_for(row(summary='Lines must have 36 inches of cover over the conduit.'))['feature'], 'depth_of_cover')
        self.assertEqual(tr.feature_for(row(summary='Cable is installed underground at approved depths and locations.'))['feature'], 'depth_of_cover')

    def test_title_decides_over_a_fee_mentioned_in_the_summary(self):
        f = tr.feature_for(row(title='ROW permit surety set at 120% of estimated cost', category='Bonds and insurance',
                               summary='The application requires a surety; a $100 permit fee also applies.', evidence='Obligation Amount (120% of estimated cost)'))
        self.assertEqual((f['feature'], f['feature_value'], f['feature_units']), ('bond', 120.0, 'percent'))

    def test_quote_naming_a_fee_keeps_its_number_a_fee(self):
        f = tr.feature_for(row(title='Right-of-way utilization permit application and bond', evidence='A $100.00 Right-A-Way application fee and the Bond Guaranty of'))
        self.assertEqual((f['feature'], f['feature_value']), ('permit_fee', 100.0))

    def test_reviewed_metric_is_kept(self):
        p = row(title='Longitudinal service connection length limit', summary='no more than 500 feet; cover applies', evidence='not to exceed 500 feet in length',
                feature='Districtwide longitudinal service connection length', value=500, units='ft', comparator='<=')
        f = tr.feature_for(p)
        self.assertEqual((f['feature'], f['feature_value'], f['feature_units'], f['feature_comparator'], f['feature_value_type']),
                         ('Districtwide longitudinal service connection length', 500, 'ft', '<=', 'reviewed metric'))


class Jurisdictions(unittest.TestCase):
    def test_statewide_records_are_state_issued(self):
        import json
        rows = json.loads((ROOT / 'data/telecom/provisions.json').read_text())
        self.assertEqual([r['id'] for r in rows if len(str(r.get('geoid') or '')) == 2 and r['jurisdiction_type'] != 'state'], [])
        township = {r['id']: r for r in rows if r['id'].startswith('oh-5571-16')}
        self.assertEqual(len(township), 2)
        self.assertTrue(all('ownship' in r['applies_to'] for r in township.values()))


if __name__ == '__main__':
    unittest.main()
