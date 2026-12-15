import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

from ordinances import validate_research_intake as v  # noqa: E402

TARGETS = {'xx-place-1': '1', 'xx-place-2': '2'}
PAGE = b'<html><p>Sec. 4.2. A <b>data center</b> is permitted by right in the I-2 Heavy Industrial district subject to Sec. 5.</p></html>'
QUOTE = 'A data center is permitted by right in the I-2 Heavy Industrial district'


def row(**kw):
    r = {'target_id': 'xx-place-1', 'proposed_status': 'blocked', 'reason': 'publisher 403',
         'sources_checked': [{'url': 'https://example.gov/code', 'http_status': 403, 'note': ''}],
         'candidate_rules': [], 'pending': [], 'researched_at': '2026-12-14T20:50:00'}
    r.update(kw)
    return r


def rule(**kw):
    r = {'source_url': 'https://example.gov/code', 'quote': QUOTE, 'locator': 'Sec. 4.2', 'dc_specific': True,
         'rule_kind': 'use_permission', 'districts': [{'district': 'I-2', 'path': 'by_right'}],
         'adopted': None, 'ordinance_no': None}
    r.update(kw)
    return r


class Pinning(unittest.TestCase):
    def test_missing_pinned_bytes_never_repin_silently(self):
        with tempfile.TemporaryDirectory() as d:
            old_store, old_fetch = v.STORE, v.fetch
            v.STORE, v.fetch = Path(d), (lambda url: PAGE)
            try:
                lock = {'https://example.gov/code': 'a' * 64}
                body, sha, why = v.source_bytes('https://example.gov/code', lock, None)
                self.assertIn('pinned bytes missing', why)
                body, sha, why = v.source_bytes('https://example.gov/code', lock, 'fetch')
                self.assertIn('source changed', why)
                self.assertEqual(lock['https://example.gov/code'], 'a' * 64)
                lock = {'https://example.gov/code': hashlib.sha256(PAGE).hexdigest()}
                body, sha, why = v.source_bytes('https://example.gov/code', lock, 'fetch')
                self.assertEqual((body, why), (PAGE, None))
            finally:
                v.STORE, v.fetch = old_store, old_fetch


class Structure(unittest.TestCase):
    def test_blocked_row_passes(self):
        self.assertEqual(v.structure(row(), TARGETS), ([], []))

    def test_unknown_target_and_status(self):
        err, _ = v.structure(row(target_id='zz', proposed_status='maybe'), TARGETS)
        self.assertTrue(any('unknown target_id' in e for e in err))
        self.assertTrue(any('bad proposed_status' in e for e in err))

    def test_pathway_table_needs_districts(self):
        err, _ = v.structure(row(proposed_status='pathway_table', candidate_rules=[rule(districts=[])]), TARGETS)
        self.assertIn('pathway_table needs a data-center rule with coded districts', err)
        self.assertEqual(v.structure(row(proposed_status='pathway_table', candidate_rules=[rule()]), TARGETS), ([], [[]]))

    def test_quote_rules(self):
        _, rule_err = v.structure(row(proposed_status='partial', candidate_rules=[
            rule(quote='too short data center'),
            rule(quote='A warehouse is permitted by right in the I-2 Heavy Industrial district'),
            rule(adopted='July 2026', districts=[{'district': 'I-2', 'path': 'maybe'}])]), TARGETS)
        self.assertTrue(any('words' in e for e in rule_err[0]))
        self.assertIn('dc_specific quote names no data-center term', rule_err[1])
        self.assertTrue(any('adopted' in e for e in rule_err[2]))
        self.assertTrue(any('bad district' in e for e in rule_err[2]))

    def test_malformed_json_shapes_are_rejected_not_crashes(self):
        err, rule_err = v.structure('just a string', TARGETS)
        self.assertTrue(err and 'not a JSON object' in err[0])
        err, rule_err = v.structure(row(proposed_status='partial', candidate_rules=['see Sec. 4.2'],
                                        pending=['draft']), TARGETS)
        self.assertTrue('not a JSON object' in rule_err[0][0])
        self.assertIn('partial needs at least one data-center rule', err)
        self.assertTrue(any('pending item without source_url' in e for e in err))

    def test_adopted_must_be_zero_padded(self):
        self.assertFalse(v.iso_date('2026-1-5'))
        self.assertTrue(v.iso_date('2026-01-05'))

    def test_no_silent_downgrade(self):
        err, _ = v.structure(row(proposed_status='blocked'), TARGETS, current={'xx-place-1': 'pending_only'})
        self.assertTrue(any('lowers pending_only to blocked' in e for e in err))
        self.assertEqual(v.structure(row(), TARGETS, current={'xx-place-1': 'blocked'})[0], [])

    def test_contradictions(self):
        err, _ = v.structure(row(proposed_status='no_dc_provision_found', candidate_rules=[rule()]), TARGETS)
        self.assertIn('no_dc_provision_found contradicts its own data-center rules', err)
        err, _ = v.structure(row(proposed_status='pending_only'), TARGETS)
        self.assertTrue(any('pending_only needs' in e for e in err))
        self.assertEqual(v.structure(row(proposed_status='pending_only'), TARGETS, reviewed_pending={'xx-place-1'})[0], [])
        self.assertEqual(v.structure(row(proposed_status='pending_only'), TARGETS, pending_geoids={'1'})[0], [])


class Quotes(unittest.TestCase):
    def test_norm_folds_typography_and_hyphenation(self):
        self.assertEqual(v.norm('Data–Center  “use” is per-\n mitted'), 'data-center "use" is permitted')

    def test_offline_replay_is_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            store = d / 'store'
            store.mkdir()
            sha = hashlib.sha256(PAGE).hexdigest()
            (store / sha).write_bytes(PAGE)
            intake = d / 'intake'
            intake.mkdir()
            (intake / 'sources.lock.json').write_text(json.dumps({'https://example.gov/code': sha}))
            good = row(target_id='xx-place-1', proposed_status='pathway_table', candidate_rules=[rule()])
            bad = row(target_id='xx-place-2', proposed_status='partial',
                      candidate_rules=[rule(quote='A data center is prohibited in every district of the municipality')])
            (intake / 'agent-1.jsonl').write_text(json.dumps(good) + '\n' + json.dumps(bad) + '\n')
            old = v.STORE, v.TARGETS, v.PENDING, v.REVIEWS
            targets = d / 'targets.csv'
            targets.write_text('target_id,geoid\nxx-place-1,1\nxx-place-2,2\n')
            (d / 'pending.json').write_text('[]')
            (d / 'reviews.json').write_text('[]')
            v.STORE, v.TARGETS, v.PENDING, v.REVIEWS = store, targets, d / 'pending.json', d / 'reviews.json'
            try:
                outs = []
                for _ in range(2):
                    with contextlib.redirect_stdout(io.StringIO()):
                        self.assertEqual(v.main([str(intake), '--offline']), 1)
                    outs.append((intake / 'validation.json').read_text())
            finally:
                v.STORE, v.TARGETS, v.PENDING, v.REVIEWS = old
            self.assertEqual(outs[0], outs[1])
            rows = json.loads(outs[0])['rows']
            self.assertEqual([r['verdict'] for r in rows], ['accepted', 'rules_rejected'])
            self.assertTrue(rows[0]['rules'][0]['quote_matched'])
            self.assertEqual(rows[0]['rules'][0]['sha256'], sha)
            self.assertIn('quote not found in source text', rows[1]['rules'][0]['errors'])

    def test_offline_never_fetches_unpinned(self):
        with tempfile.TemporaryDirectory() as d:
            body, sha, why = v.source_bytes('https://example.gov/unpinned', {}, 'offline')
            self.assertIsNone(body)
            self.assertIn('not pinned', why)


if __name__ == '__main__':
    unittest.main()
