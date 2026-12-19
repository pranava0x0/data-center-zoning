"""Audit safeguards: selection reproducibility, denominators and rejection of unsupported scores."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
from pipeline.audit_sample import draw, digest, frame
from pipeline.audit_score import measure, score
from pipeline.cache_preflight import check


class Audit(unittest.TestCase):
    def test_draw_replay_and_frame_coverage(self):
        frozen = json.loads((R / 'data/audit/2026-12-18/draw.json').read_text())
        import shutil
        with tempfile.TemporaryDirectory() as tmp:
            replay = Path(tmp)
            for source in frozen['inputs']:
                archived = R / 'data/audit/2026-12-18/frame' / source
                src = archived if archived.exists() else R / source
                dest = replay / source
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, dest)
            rows, cuts = frame(replay)
        actual = draw(rows, frozen['size'], frozen['seed'])
        self.assertEqual(actual['sample'], frozen['sample'])
        self.assertEqual(actual['strata'], frozen['strata'])
        self.assertEqual(draw(list(reversed(rows)), frozen['size'], frozen['seed']), actual)
        self.assertEqual({r['government_type'] for r in actual['sample']},
                         {'county', 'municipality', 'township', 'special district', 'tribal'})
        self.assertTrue(any('unavailable' in r['coverage'].lower() for r in actual['sample']))
        self.assertTrue(all(s['sampled'] > 0 for s in actual['strata']))
        for path, sha in frozen['inputs'].items():
            archived = R / 'data/audit/2026-12-18/frame' / path
            self.assertEqual(digest(archived if archived.exists() else R / path), sha)
        with self.assertRaises(ValueError):
            draw(rows, 1, 1)

    def fixture(self, path):
        sample = [dict(id='one', stratum='a'), dict(id='two', stratum='b')]
        (path / 'draw.json').write_text(json.dumps(dict(draw_id='test', sample=sample,
            strata=[dict(stratum='a', population=10, sampled=1), dict(stratum='b', population=20, sampled=1)])))
        pending = dict(sample_id='two', outcome='pending', discovery=None, fields=None, currency=None)
        reviewed = dict(sample_id='one', outcome='reviewed', independent_search=True,
            searcher='reviewer', reviewer_model_family='independent family', searched_at='2026-12-18',
            minutes=25, search_notes='Read the full code and amendment index before atlas comparison.',
            documents=[dict(url='https://example.gov/code', edition='2026 edition', locator='section 1')],
            provisions=[dict(document_url='https://example.gov/code', locator='section 1', quote='Data center')],
            discovery=True, fields=[dict(key='height', expected=35, observed=30)],
            currency=[dict(key='edition', expected='2026', observed='2026')], comparison_notes='Height disagrees.')
        worksheet = dict(draw_sha256=digest(path / 'draw.json'), labels=[reviewed, pending])
        (path / 'adjudications.json').write_text('[]')
        return worksheet

    def report(self, path, worksheet):
        (path / 'labels.json').write_text(json.dumps(worksheet))
        return score(path)

    def test_mixed_results_and_zero_denominators(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            w = self.fixture(p)
            result = self.report(p, w)
            self.assertEqual(result['metrics']['discovery']['percent'], 100)
            self.assertEqual(result['metrics']['fields']['percent'], 0)
            self.assertEqual(result['strata'][1]['metrics']['fields']['percent'], None)
            self.assertEqual(result['review_minutes'], 25)
            w['labels'][0].update(outcome='no_applicable_document', discovery=None, fields=None, currency=None)
            result = self.report(p, w)
            self.assertIsNone(result['metrics']['discovery']['percent'])
            self.assertEqual(result['outcomes']['no_applicable_document'], 1)

    def test_reject_tampering_duplicate_labels_and_unsupported_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            base = self.fixture(p)
            for change in ('duplicate', 'independence', 'evidence', 'minutes', 'unknown label', 'adjudication'):
                w = copy.deepcopy(base)
                r = w['labels'][0]
                if change == 'duplicate': w['labels'][1] = r
                if change == 'independence': r['independent_search'] = False
                if change == 'evidence': r['documents'][0]['edition'] = None
                if change == 'minutes': r['minutes'] = float('nan')
                if change == 'unknown label': r['fields'][0]['expected'] = None
                if change == 'adjudication': r['adjudication'] = 'absent'
                with self.subTest(change=change), self.assertRaises(ValueError):
                    self.report(p, w)
            (p / 'draw.json').write_text((p / 'draw.json').read_text() + ' ')
            with self.assertRaisesRegex(ValueError, 'Draw changed'):
                self.report(p, base)

    def test_intervals_do_not_treat_missing_as_failure(self):
        self.assertIsNone(measure([])['wilson_95'])
        m = measure([True, False])
        self.assertEqual((m['numerator'], m['denominator']), (1, 2))
        self.assertAlmostEqual(m['wilson_95'][0], 9.45, places=2)
        self.assertAlmostEqual(m['wilson_95'][1], 90.55, places=2)

    def test_cache_preflight_reports_missing_and_altered_evidence(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            (p / 'output').mkdir()
            (p / 'cache/sources').mkdir(parents=True)
            sha = hashlib.sha256(b'pdf').hexdigest()
            (p / 'output/rules.json').write_text(json.dumps([dict(id='r', url='https://example.gov',
                check='snapshot_match', sha256=sha)]))
            (p / 'output/source_index.json').write_text(json.dumps({'https://example.gov': dict(text_sha256='old')}))
            (p / 'cache/sources' / (sha + '.bin')).write_bytes(b'pdf')
            self.assertEqual(check(p)[0]['problem'], 'missing')
            (p / 'cache/sources' / (sha + '.txt')).write_text('altered')
            self.assertEqual(check(p)[0]['problem'], 'hash mismatch')
            (p / 'output/ordinance').mkdir()
            (p / 'output/ordinance/moratorium_actions.csv').write_text(
                'measure_id,sequence,url,source_sha256,check\n'
                + 'pause,1,https://example.gov,' + sha + ',source_match\n')
            self.assertEqual({r['rule_id'] for r in check(p)}, {'r', 'pause:1'})


if __name__ == '__main__':
    unittest.main()
