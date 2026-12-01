import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

from pipeline import ordinance_depth as od  # noqa: E402
from pipeline import scope_audit as sa  # noqa: E402
from lib.telecom_row_control import resolve, urban_localities, base  # noqa: E402


def rule(**k):
    r = dict(id='x', state='VA', jurisdiction='Somewhere', check='snapshot_match', locator='§ 1', evidence='quote', scope_class='data_center_specific', map_geoid='51001', pathways=[])
    r.update(k)
    return r


class Editions(unittest.TestCase):
    def test_blank_dates_are_explicit_unknown(self):
        row = od.editions([rule()], [], {})[0]
        for k in ('adopted', 'effective', 'expires', 'ordinance_no', 'supersedes'):
            self.assertEqual(row[k], 'unknown')

    def test_research_row_value_wins_and_basis_travels(self):
        row = od.editions([rule(adopted='2026-01-02')], [], {})[0]
        self.assertEqual((row['adopted'], row['adopted_basis']), ('2026-01-02', 'research row'))

    def test_ordinance_number_parsed_whole(self):
        for locator, number in [('Signed Ordinance 26-6-3 §IV', '26-6-3'), ('Ordinance 2024.029 and Resolution', '2024.029'),
                                ('Ordinance 0847-26-ORD, §2', '0847-26-ORD'), ('O-23-72 §1', 'O-23-72'), ('Plan A, 24-O-1218', '24-O-1218')]:
            row = od.editions([rule(locator=locator)], [], {})[0]
            self.assertEqual((row['ordinance_no'], row['ordinance_no_basis']), (number, 'parsed from locator'), locator)

    def test_moratorium_end_fills_expiry_only_when_dated(self):
        reg = [dict(measure_id='m', rule_ids=['x'], end='2027-06-15'), dict(measure_id='n', rule_ids=['y'], end='open as of 2026-11-29')]
        rows = od.editions([rule(topic='moratorium'), rule(id='y', topic='moratorium')], reg, {})
        self.assertEqual(rows[0]['expires'], '2027-06-15')
        self.assertEqual(rows[1]['expires'], 'unknown')


    def test_moratorium_end_is_not_inherited_by_a_standing_requirement(self):
        reg = [dict(measure_id='m', rule_ids=['x', 'cup', 'p'], end='2027-08-31')]
        rows = od.editions([rule(topic='moratorium'), rule(id='cup', topic='conditional_use', pathways=[{'path': 'conditional use permit'}]),
                            rule(id='p', topic='use permission', pathways=[{'path': 'temporary pause'}])], reg, {})
        self.assertEqual([r['expires'] for r in rows], ['2027-08-31', 'unknown', '2027-08-31'])
        self.assertEqual(rows[1]['expires_basis'], '')


class Register(unittest.TestCase):
    def run_register(self, measures, rules=None):
        original = od.c.read
        od.c.read = lambda p, d: {'as_of': '2026-11-29', 'measures': measures} if str(p).endswith('moratoria.json') else original(p, d)
        try:
            return od.load_register(rules or [rule()])
        finally:
            od.c.read = original

    def measure(self, **k):
        m = dict(measure_id='m', state='VA', jurisdiction='Somewhere', rule_ids=['x'], covered_use='data centers', dc_specific=True,
                 status='in effect', status_as_of='2026-11-29',
                 actions=[dict(action='adopt', date='2026-01-01', ends='2026-12-31', url='https://example.gov/a', locator='§1', evidence='pauses data centers', instrument_status='signed or recorded')])
        m.update(k)
        return m

    def test_first_action_must_be_adoption(self):
        m = self.measure()
        m['actions'][0]['action'] = 'extend'
        with self.assertRaises(ValueError):
            self.run_register([m])

    def test_bad_end_value_rejected(self):
        m = self.measure()
        m['actions'][0]['ends'] = 'next summer'
        with self.assertRaises(ValueError):
            self.run_register([m])

    def test_unarchived_action_is_held_and_measure_incomplete(self):
        _, measures, actions = self.run_register([self.measure()])
        self.assertTrue(actions[0]['check'].startswith('held'))
        self.assertFalse(measures[0]['complete'])
        self.assertEqual(measures[0]['start'], 'unknown')

    def test_proposed_instrument_never_verifies(self):
        m = self.measure()
        m['actions'][0]['instrument_status'] = 'proposed or unsigned'
        original = od.source_text
        od.source_text = lambda url: ('abc', 'pauses data centers')
        try:
            _, measures, actions = self.run_register([m])
        finally:
            od.source_text = original
        self.assertEqual(actions[0]['check'], 'held: proposed or unsigned instrument')
        self.assertEqual((measures[0]['start'], measures[0]['extensions']), ('unknown', 0))

    def test_missing_instrument_status_rejected(self):
        m = self.measure()
        del m['actions'][0]['instrument_status']
        with self.assertRaises(ValueError):
            self.run_register([m])

    def test_removed_passage_enters_review_queue(self):
        original = od.c.read
        pins = {'x': {'sha256': 'old', 'record_sha256': 'r'}}
        od.c.read = lambda p, d: pins if str(p).endswith('review_pins.json') else original(p, d)
        try:
            items = od.review_queue([rule(check='passage_not_matched', sha256='new', url='https://example.gov/x')])
        finally:
            od.c.read = original
        self.assertEqual([i['rule_id'] for i in items], ['x'])

    def test_any_changed_pinned_source_enters_review_queue(self):
        original = od.c.read
        pins = {'x': {'sha256': 'old', 'record_sha256': 'r'}}
        od.c.read = lambda p, d: pins if str(p).endswith('review_pins.json') else original(p, d)
        try:
            run = lambda **k: od.review_queue([rule(url='https://example.gov/x', **k)])
            scan = run(check='scan_needs_review', sha256='new')
            self.assertEqual([(i['rule_id'], i['check'], i['diff']) for i in scan], [('x', 'scan_needs_review', None)])
            self.assertIn('no text layer', scan[0]['note'])
            self.assertEqual([i['check'] for i in run(check='snapshot_integrity_failure', sha256='new')], ['snapshot_integrity_failure'])
            self.assertEqual(run(check='scan_needs_review', sha256='old'), [])
            self.assertEqual(run(check='retrieval_unavailable', sha256=None), [])
        finally:
            od.c.read = original

    def test_tracker_ids_become_deep_links(self):
        ms = [dict(measure_id='m', tracker_ids=['reno-city-2026-05']), dict(measure_id='n')]
        self.assertEqual(od.tracker_links(ms), 1)
        self.assertEqual(ms[0]['tracker_links'], ['https://pranava0x0.github.io/datacenterpolicytracker/#moratorium/reno-city-2026-05'])
        self.assertEqual(ms[1]['tracker_links'], [])
        with self.assertRaises(ValueError):
            od.tracker_links([dict(measure_id='x', tracker_ids='reno')])

    def test_dc_specific_vocabulary(self):
        with self.assertRaises(ValueError):
            self.run_register([self.measure(dc_specific='yes')])


class Targets(unittest.TestCase):
    def test_general_rule_does_not_cover_a_target(self):
        targets = [dict(target_id='t', geoid='51001', state='VA', layer='county', name='A', markers='3', rank_in_layer='1', basis='b', cutoff='2026-11-29')]
        original = od.read_csv
        od.read_csv = lambda p: targets
        try:
            general = od.target_coverage([rule(scope_class='general', pathways=[{'path': 'permitted use'}])], {})[0]
            specific = od.target_coverage([rule(pathways=[{'path': 'permitted use'}])], {})[0]
        finally:
            od.read_csv = original
        self.assertEqual(general['status'], 'not_reviewed')
        self.assertEqual(specific['status'], 'pathway_table')

    def test_frozen_target_list(self):
        with (ROOT / 'data/ordinance/targets.csv').open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), len({r['target_id'] for r in rows}))
        self.assertEqual({r['cutoff'] for r in rows}, {'2026-11-29'})
        self.assertFalse({r['layer'] for r in rows} - {'county', 'place', 'township'})


class ScopeAudit(unittest.TestCase):
    def test_term_in_quote(self):
        self.assertEqual(sa.audit(rule(evidence='Data centers require a special exception'))[0], 'specific: term in quote')

    def test_general_quote_naming_data_centers_is_flagged(self):
        self.assertEqual(sa.audit(rule(scope_class='general', evidence='data center'))[0], 'general: quote names a data center term')

    def test_defined_term_passes_through_its_definition(self):
        d = rule(id='dc-dc-eef-definition', state='DC', evidence='The term includes Data Center, Server Farm')
        r = rule(id='u', state='DC', evidence='An electronic equipment facility is permitted', sha256='none')
        self.assertEqual(sa.audit(r, {d['id']: d})[0], 'specific: defined term (dc-dc-eef-definition)')
        self.assertEqual(sa.audit(r, {})[0], 'specific: term not found in source')

    def test_published_audit_has_no_failures(self):
        audit = json.loads((ROOT / 'output/scope_audit.json').read_text())
        self.assertEqual(audit['failed'], [])


class RoadMaintenance(unittest.TestCase):
    def test_district_label_is_stripped_only_when_needed(self):
        known = {'bristol', 'abingdon', 'salem', 'bedford', 'lynchburg'}
        self.assertEqual(resolve(['Bristol Abingdon', 'Bristol', 'Salem Bedford', 'Salem', 'Lynchburg'], known), ['Abingdon', 'Bristol', 'Bedford', 'Salem', 'Lynchburg'])

    def test_unknown_locality_fails(self):
        with self.assertRaises(ValueError):
            resolve(['Bristol Nowhere'], {'bristol'})

    def test_attachment_c_lines(self):
        text = 'header\nPERMIT REVENUE\nBristol Abingdon 121.72 $936.01 $234.00\nDistrict Total 1,677.62 12,900.67$ 3,225.17$\nUrban Total 26,497.87 203,764.99$ 50,941.25$\n'
        self.assertEqual(urban_localities(text), ['Bristol Abingdon'])
        self.assertEqual(base('Town Of Vienna'), 'vienna')

    def test_every_roster_authority_has_a_finding(self):
        with (ROOT / 'output/telecom/row_control.csv').open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 323)
        counts = {k: sum(r['road_maintenance'] == k for r in rows) for k in ('locality_maintained', 'county_maintained', 'vdot_agency')}
        self.assertEqual(counts, dict(locality_maintained=85, county_maintained=2, vdot_agency=1))
        cities = [r for r in rows if r['jurisdiction_type'] == 'city']
        self.assertTrue(all(r['road_maintenance'] == 'locality_maintained' for r in cities))
        self.assertTrue(all(r['road_maintenance_evidence'] == 'inferred from absence' for r in rows if r['road_maintenance'] == 'vdot_presumed'))


if __name__ == '__main__':
    unittest.main()
