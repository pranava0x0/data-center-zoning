"""Independent contract checks for downloadable tables and the deployed Pages artifact."""
import csv
import hashlib
import json
import re
import sys
import unittest
import zipfile
from pathlib import Path
from urllib.parse import urlsplit, unquote

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
from pipeline.publish_site import feature_rows, build, moratorium_page, BASE
from lib.telecom_evidence import parse_vdot


class Publication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build()
        cls.site = R / '_site'
        cls.d = cls.site / 'downloads'
        cls.t = json.loads((cls.d / 'telecom-release.json').read_text())

    def csv(self, name):
        with (self.d / name).open(newline='') as f:
            return list(csv.DictReader(f))

    def test_audit_publication_uses_validated_labels(self):
        from pipeline.audit_score import score
        report = json.loads((self.d / 'audit-scores.json').read_text())
        self.assertEqual(report, score(R / 'data/audit/2026-12-18'))
        for name in ('draw', 'labels', 'adjudications'):
            self.assertEqual((self.d / ('audit-' + name + '.json')).read_bytes(),
                             (R / ('data/audit/2026-12-18/' + name + '.json')).read_bytes())
        page = (self.site / 'accuracy.html').read_text()
        self.assertIn('National accuracy and completeness are unknown', page)
        if any(m['denominator'] == 0 for m in report['metrics'].values()):
            self.assertIn('Not measured', page)
        self.assertIn('accuracy.html', (self.site / 'index.html').read_text())
        self.assertIn('accuracy.html', (self.site / 'sitemap.xml').read_text())

    def test_timeline_has_labeled_keyboard_accessible_scroll_region(self):
        page = (self.site / 'moratoria.html').read_text()
        self.assertIn('class="moratorium-table" role="region" aria-label="Moratorium timeline" tabindex="0"><table>', page)
        self.assertIn('.moratorium-table{max-width:100%;overflow-x:auto}', page)

    def test_recent_rules_require_adopted_status_and_passing_source_check(self):
        base = dict(state='VA', jurisdiction='Example', topic='noise',
                    adopted='2026-01-01', check='snapshot_match')
        rows = [dict(base, id='adopted-rule', document_status='adopted'),
                dict(base, id='visual-rule', document_status='adopted', check='visual_source_check')]
        for status in ('agency_guidance', 'official_adoption_summary', 'issued_permit'):
            rows.append(dict(base, id=status, document_status=status))
        rows.append(dict(base, id='held-rule', document_status='adopted', check='source_changed'))
        page = moratorium_page(rows)
        self.assertIn('records.html#adopted-rule', page)
        self.assertIn('records.html#visual-rule', page)
        for row in rows[2:]:
            self.assertNotIn('records.html#' + row['id'], page)
        actual = (self.site / 'moratoria.html').read_text().split('<h2>Most recently adopted')[1]
        rules = {r['id']: r for r in json.loads((self.d / 'data-center-research.json').read_text())}
        ids = re.findall(r'records.html#([^"<>]+)', actual)
        self.assertTrue(ids)
        self.assertTrue(all(rules[i]['document_status'] == 'adopted' for i in ids))

    def test_published_upstream_contract_files_are_verifiable(self):
        manifest = json.loads((self.d / 'compass-contract-manifest.json').read_text())
        for item in manifest['files']:
            self.assertEqual(hashlib.sha256((self.d/item['download_name']).read_bytes()).hexdigest(), item['sha256'])
        status = json.loads((self.d/'national-research-status.json').read_text())
        self.assertEqual(status['area_count'],56)
        self.assertEqual(status['history_replay']['missing_jurisdictions'],['MP'])
        self.assertIn('Feature', (self.site/'explorer.html').read_text())

    def test_manifest_and_zip_roundtrip(self):
        manifest = json.loads((self.d / 'manifest.json').read_text())
        self.assertEqual(manifest['release'], '2026-12-18-v3')
        self.assertEqual(manifest['schema_version'], '1.2.0')
        archive=next(self.d.glob('*.zip'))
        self.assertEqual((self.d/'archive.sha256').read_text().split()[0],hashlib.sha256(archive.read_bytes()).hexdigest())
        with zipfile.ZipFile(archive) as z:
            for item in manifest['files']:
                b = (self.d / item['name']).read_bytes()
                self.assertEqual(item['sha256'], hashlib.sha256(b).hexdigest(), item['name'])
                self.assertEqual(item['bytes'], len(b))
                self.assertEqual(z.read(item['name']), b)
                if 'rows' in item:
                    self.assertEqual(len(self.csv(item['name'])), item['rows'])

    def test_feature_keys_units_and_technology_isolation(self):
        rows = json.loads((self.d / 'features.json').read_text())
        self.assertEqual(len(rows), len({r['feature_id'] for r in rows}))
        rules = {r['id']: r for r in json.loads((self.d / 'data-center-research.json').read_text())}
        tc = {r['id']: r for r in self.t['provisions']}
        for r in rows:
            source = (rules if r['technology'] == 'data_center' else tc)[r['rule_id']]
            self.assertEqual(source['document_status'], 'adopted')
            if r['technology']=='fiber_telecom':
                self.assertEqual(source['publication_status'],'published')
                self.assertEqual(r['jurisdiction_type'],source['jurisdiction_type'])
                self.assertEqual(r['scope_class'],source['scope_class'])
            self.assertIsInstance(r['geoid'], (str, type(None)))
            self.assertRegex(r['source_sha256'], r'^[a-f0-9]{64}$')
            self.assertTrue(r['source_url'].startswith('https://'))
            if r['value'] is not None:
                self.assertTrue(r['units'])
                self.assertTrue(r['comparator'])
        setbacks = [r for r in rows if r['rule_id'] == 'va-fx-setback']
        self.assertEqual([(r['value'], r['units'], r['comparator']) for r in setbacks], [(200, 'ft', '>='), (300, 'ft', '>=')])
        self.assertIn('principal building', setbacks[1]['summary'])
        self.assertEqual(len(rows), len(self.csv('features.csv')))
        self.assertTrue(any((r['geoid'] or '').startswith('0') and len(r['geoid']) >= 5 for r in rows))

    def test_telecom_instrument_event_and_location_joins(self):
        instruments = {i['id']: i for i in self.t['instruments']}
        self.assertEqual(len(instruments), len(self.t['instruments']))
        self.assertEqual(len({e['id'] for e in self.t['events']}), len(self.t['events']))
        self.assertEqual(len({r['id'] for r in self.t['locations']}),len(self.t['locations']))
        for row in self.t['events'] + self.t['locations']:
            self.assertIn(row['instrument_id'], instruments)
        for i in instruments.values():
            self.assertEqual(i['data_center_relationship'], 'not established')
            self.assertIsNone(i['project_id'])
            if i['instrument_type'] == 'land_use_permit':
                self.assertEqual(i['status'], 'APPROVED')
                self.assertEqual(i['validity'], 'unconfirmed')
        fixture = instruments['va-vdot-98688']
        self.assertEqual(fixture['identifier'], '949:61269')
        self.assertEqual(fixture['identifier_type'], 'application_number')
        self.assertEqual(fixture['completion_date'], '2026-10-19')
        self.assertEqual(fixture['original_target'], '2025-10-16')
        self.assertNotEqual(fixture['revised_target'], fixture['completion_date'])
        self.assertTrue(fixture['source_inconsistency'])
        dates = [e['date'] for e in self.t['events'] if e['instrument_id'] == fixture['id']]
        self.assertIn('2025-08-21', dates)
        easement = instruments['va-fairfax-newington-easement']
        self.assertEqual(easement['instrument_type'], 'easement_authorization')
        self.assertIn('May 21, 2024',easement['row_controller'])
        self.assertIn('unconfirmed',easement['validity'])
        self.assertEqual(len([e for e in self.t['events'] if e['instrument_id'] == easement['id']]), 2)
        for l in self.t['locations']:
            self.assertIsNone(l['geometry'])

    def test_telecom_publication_and_adoption_boundaries(self):
        all_rows={r['id']:r for r in self.t['provisions']}
        self.assertEqual(len(all_rows),len(self.t['provisions']))
        published={r['id'] for r in self.csv('telecom-published.csv')}
        held={r['id'] for r in self.csv('telecom-held.csv')}
        self.assertFalse(published & held)
        self.assertEqual(published | held,set(all_rows))
        self.assertEqual(len(published),532)
        self.assertEqual(len(held),17)
        self.assertTrue(all(all_rows[i]['document_status']!='adopted' and all_rows[i].get('hold_reason') for i in held))
        features=json.loads((self.d/'features.json').read_text())
        feature_ids={r['rule_id'] for r in features if r['technology']=='fiber_telecom'}
        self.assertFalse(feature_ids & held)
        lease='tx-elpaso-mcallen-dc-conduit-lease-2019'
        self.assertIn(lease,published)
        self.assertNotIn(lease,feature_ids)
        self.assertEqual(all_rows[lease]['record_type'],'lease_authorization')
        self.assertEqual(all_rows[lease]['framework_role'],'project_condition')
        self.assertTrue(all(all_rows[i]['document_status']=='adopted' for i in feature_ids))
        self.assertTrue(any(all_rows[i]['jurisdiction_type']=='town' for i in feature_ids))
        self.assertTrue(any(all_rows[i]['jurisdiction_type']=='county' for i in feature_ids))
        self.assertFalse(any(all_rows[i]['record_type']=='agency_guidance' for i in feature_ids))
        self.assertIn('mp-public-row-work-permit', feature_ids)
        self.assertIn('vi-dpw-utility-traffic-control-plan', published)
        self.assertNotIn('vi-dpw-utility-traffic-control-plan', feature_ids)
        scope=json.loads((self.d/'telecom-scope.json').read_text())
        self.assertEqual(set(scope['states']), {r['state'] for r in json.loads((self.d/'national-research-status.json').read_text())['jurisdictions']})
        self.assertEqual(scope['progress']['core_cells'],280)
        self.assertEqual(scope['progress']['by_status']['not_searched'],21)
        deadlines=[r for r in features if r['rule_id']=='va-telecom-small-cell-60-days']
        # Both the deadline and conditional extension must survive flattening.
        self.assertEqual({(r['value'],r['units']) for r in deadlines},{(60,'days'),(30,'days')})
        self.assertTrue(all(r['condition'] for r in deadlines))
        town=next(r for r in features if r['rule_id']=='va-leesburg-utility-easement-exchange')
        self.assertIn('adjacent or approximately adjacent',town['condition'])
        self.assertIn('devoted to public use',town['condition'])
        # A local zoning definition that names network equipment is a local rule, never a state tax incentive.
        self.assertFalse([r['id'] for r in self.t['provisions'] if r['framework_role']=='state_tax_incentive' and r['jurisdiction_type']!='state'])
        html=(self.site/'telecom.html').read_text()
        self.assertIn('Held research (17)',html)
        self.assertIn('not established as current adopted requirements',html)
        for instrument in self.t['instruments']:
            if instrument['status']!='APPROVED' and instrument['instrument_type']!='easement_authorization':
                self.assertEqual(instrument['instrument_type'],'application')
                self.assertEqual(instrument['validity'],'unconfirmed')

    def test_authority_backlog_and_coverage_are_reproducible(self):
        rows=self.csv('telecom-authority_coverage.csv')
        self.assertEqual(len(rows),323)
        self.assertEqual(len({r['authority_id'] for r in rows}),323)
        self.assertTrue(all(r['state']=='VA' and r['roster_vintage']=='2022' for r in rows))
        self.assertTrue(all(r['row_control']==r['road_maintenance_summary'] and 'not fee ownership' in r['road_maintenance_limits'] for r in rows))
        self.assertEqual({r['road_maintenance'] for r in rows},{'locality_maintained','county_maintained','vdot_presumed','vdot_agency'})
        self.assertTrue(all(r['road_maintenance_evidence']=='inferred from absence' for r in rows if r['road_maintenance']=='vdot_presumed'))
        leesburg=next(r for r in rows if r['authority']=='Town Of Leesburg')
        self.assertEqual(leesburg['source_review'],'partial')
        self.assertIn('leesburg',json.loads(leesburg['blocked_check_ids']))
        coverage=json.loads((self.d/'coverage.json').read_text())
        self.assertEqual((coverage['fiber_telecom']['numerator'],coverage['fiber_telecom']['denominator']),(3,4))
        self.assertEqual((coverage['fiber_telecom_virginia']['numerator'],coverage['fiber_telecom_virginia']['denominator']),(10,323))
        self.assertEqual(sum(r['source_review']=='verified' for r in rows),10)
        self.assertTrue(any(r['source_review']=='not reviewed' and json.loads(r['history_review'])==['not searched'] for r in rows))

    def test_unavailable_sources_are_not_zero_findings(self):
        row = next(r for r in self.t['coverage'] if r['id'] == 'leesburg')
        self.assertEqual(row['source_review'], 'blocked')
        self.assertNotIn('result_count', row)
        coverage = json.loads((self.d / 'coverage.json').read_text())
        for c in coverage.values():
            self.assertIsNone(c['national_completeness'])
            self.assertEqual(c['percent'], round(100 * c['numerator'] / c['denominator'], 1))

    def test_hosted_index_including_seo_metadata_fits_the_byte_budget(self):
        policy=json.loads((R/'tests/uat-budgets.json').read_text())
        scale=policy['portableScale']
        rows=len(self.csv('data-center-history.csv'))+sum(len(self.t[k]) for k in ('provisions','instruments','events'))
        requirements=len(json.loads((R/'output/rules.json').read_text()))+len(self.t['provisions'])
        limit=min(scale['hardCapBytes'],policy['max']['coldAssetBytes']+max(0,rows-scale['baselineRows'])*scale['bytesPerAdditionalRow']+max(0,requirements-scale['baselineRequirements'])*scale['bytesPerAdditionalRequirement'])
        self.assertLessEqual((self.site/'index.html').stat().st_size,limit)

    def test_csv_cells_do_not_execute_formulas(self):
        for p in self.d.glob('*.csv'):
            with p.open(newline='') as f:
                for row in csv.reader(f):
                    for cell in row:
                        self.assertFalse(cell.startswith(('=', '+', '-', '@', '\t', '\r')), (p.name, cell[:80]))

    def test_published_rules_export_matches_reviewed_records(self):
        rows = self.csv('data-center-rules.csv')
        approved = {r['id'] for r in json.loads((self.d / 'data-center-research.json').read_text()) if r['check'] in ('snapshot_match', 'visual_source_check')}
        self.assertEqual(approved, {r['id'] for r in rows})
        self.assertEqual(len(rows), len(approved))
        histories = self.csv('data-center-history.csv')
        self.assertEqual(len(histories), len({r['id'] for r in histories}))
        self.assertFalse(any('va-vdot-' in r['id'] for r in histories))
        self.assertTrue(all(r['issuer_evidence'].strip() for r in histories))
        for r in histories:
            if r['issuer_verification']=='inferred':self.assertEqual(r['issuer_role'],'publisher')

    def test_seo_and_static_answer_pages(self):
        for name in ['index.html', 'about.html', 'downloads.html', 'records.html','telecom.html']:
            s = (self.site / name).read_text()
            self.assertIn('name="description"', s)
            self.assertIn('rel="canonical"', s)
            self.assertIn('<h1>', s)
        self.assertIn('application/ld+json', (self.site / 'index.html').read_text())
        self.assertIn('national completeness', (self.site / 'llms.txt').read_text().lower())
        self.assertIn(BASE + 'sitemap.xml', (self.site / 'robots.txt').read_text())
        self.assertNotIn('cache', {p.name for p in self.site.iterdir()})
        self.assertTrue((self.site / '.nojekyll').exists())

    def test_all_local_public_links_resolve(self):
        for p in self.site.glob('*.html'):
            for link in re.findall(r'(?:href|src)="([^"]+)"', p.read_text()):
                url = urlsplit(link)
                if url.scheme or url.netloc or not url.path or url.path.startswith('blob:'):
                    continue
                target=(p.parent / unquote(url.path)).resolve()
                self.assertTrue(target.is_relative_to(self.site.resolve()), (p.name, link, 'escapes site artifact'))
                self.assertTrue(target.is_file(), (p.name, link))


if __name__ == '__main__':
    unittest.main()
