import copy
import importlib.util
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from lib import telecom_state_scope as tss  # noqa: E402

spec = importlib.util.spec_from_file_location('telecom_intake', ROOT / 'scripts/collectors/telecom_intake.py')
intake = importlib.util.module_from_spec(spec)
spec.loader.exec_module(intake)

def module(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


apply_verdicts = module('telecom_apply_verdicts', 'scripts/pipeline/telecom_apply_verdicts.py')
ledger = module('telecom_validation_ledger', 'scripts/pipeline/telecom_validation_ledger.py')
live = module('telecom_live_check', 'scripts/pipeline/telecom_live_check.py')


def provision(**kw):
    row = dict(id='xx-row', state='VA', jurisdiction='Virginia', jurisdiction_type='state', state_dimension='dot_row_permit', source_id='src',
               scope_class='general', publication_status='published', brief='b')
    row.update(kw)
    return row


class StateScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry, cls.provisions, cls.sources = tss.load()

    def test_committed_matrix_is_valid(self):
        self.assertEqual(tss.problems(self.registry, self.provisions, self.sources), [])

    def test_every_state_row_has_a_known_dimension(self):
        dims = {d['key'] for d in self.registry['dimensions']}
        for p in self.provisions:
            if p['jurisdiction_type'] == 'state':
                self.assertIn(p.get('state_dimension'), dims, p['id'])
            else:
                self.assertNotIn('state_dimension', p, p['id'])

    def test_found_is_derived_not_typed(self):
        reg = copy.deepcopy(self.registry)
        reg['states']['WY']['cells']['dot_row_permit'] = dict(status='found', searched=[dict(url='https://x.gov', source_title='t', date='2026-12-04', result='r')])
        self.assertTrue(any('found is derived' in e for e in tss.problems(reg, self.provisions, self.sources)))

    def test_none_found_needs_a_dated_official_url_and_result(self):
        reg = copy.deepcopy(self.registry)
        reg['states']['WY']['cells']['dot_row_permit'] = dict(status='none_found', searched=[dict(url='wyoming dot', source_title='', date='soon', result='')])
        errs = tss.problems(reg, self.provisions, self.sources)
        for text in ('http(s) URL', 'title and a result', 'ISO date'):
            self.assertTrue(any(text in e for e in errs), text)

    def test_none_found_cannot_contradict_a_provision(self):
        reg = copy.deepcopy(self.registry)
        reg['states']['VA']['cells']['dot_row_permit'] = dict(status='none_found', searched=[dict(url='https://x.gov', source_title='t', date='2026-12-04', result='r')])
        self.assertTrue(any('contradicts' in e for e in tss.problems(reg, self.provisions, self.sources)))

    def test_state_rows_need_dimension_and_local_rows_must_not_have_one(self):
        rows = [provision(state_dimension=None), provision(id='local', jurisdiction_type='county', state_dimension='dot_row_permit')]
        errs = tss.problems(self.registry, rows, {'src': {}})
        self.assertTrue(any('without a known state_dimension' in e for e in errs))
        self.assertTrue(any('local row carries' in e for e in errs))

    def test_progress_counts_core_cells_only(self):
        rows, _ = tss.matrix(self.registry, [provision()])
        prog = tss.progress(rows)
        core = sum(d['priority'] == 'core' for d in self.registry['dimensions'])
        self.assertEqual(prog['core_cells'], 56 * core)
        self.assertEqual(prog['jurisdiction_count'], 56)
        self.assertEqual(prog['by_status']['found'], 1)
        held, _ = tss.matrix(self.registry, [provision(publication_status='held')])
        cell = next(r for r in held if r['state'] == 'VA' and r['dimension'] == 'dot_row_permit')
        self.assertEqual((cell['status'], cell['published'], cell['held'], cell['briefs']), ('found', 0, 1, []))

    def test_territories_remain_open_and_missing_area_is_rejected(self):
        rows, _ = tss.matrix(self.registry, self.provisions)
        territory = [r for r in rows if r['state'] in {'AS', 'GU', 'MP', 'PR', 'VI'}]
        self.assertEqual(len(territory), 5 * len(self.registry['dimensions']))
        core = [r for r in territory if r['priority'] == 'core']
        self.assertEqual(tss.progress(core)['by_status'], dict(found=2, none_found=0, blocked=2, not_searched=21))
        self.assertTrue(all(r['status'] == 'not_searched' and not r['provision_ids'] for r in territory if r['state'] == 'AS'))
        reg = copy.deepcopy(self.registry)
        reg['states']['XX'] = reg['states'].pop('MP')
        self.assertTrue(any("missing ['MP'], unexpected ['XX']" in e for e in tss.problems(reg, self.provisions, self.sources)))


    def test_row_rules_match_the_publication_tests(self):
        sources = {'src': {'url': 'http://example.gov/x'}}
        rows = [provision(id='guidance', record_type='agency_guidance', document_status='adopted', source_id='src'),
                provision(id='heldpub', publication_status='held', document_status='adopted', hold_reason='x')]
        errs = tss.problems(self.registry, rows, sources)
        for text in ('agency guidance cannot be document_status adopted: guidance', 'only held rows, are filed proposals: heldpub',
                     'adopted row needs an https source URL: guidance'):
            self.assertTrue(any(text in e for e in errs), text)


class Tools(unittest.TestCase):
    def run_script(self, *args):
        import subprocess
        return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, cwd=ROOT)

    def test_plan_then_review_flags_unresolved_and_rejected_cells(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            r = self.run_script(ROOT / 'scripts/pipeline/telecom_research_plan.py', '--out', d, '--dimension', 'small_wireless', '--status', 'none_found', '--batches', '2')
            self.assertEqual(r.returncode, 0, r.stderr)
            plan = json.loads((d / 'plan.json').read_text())
            self.assertEqual(len(plan), 2)
            first = plan[0]['cells'][0]
            self.assertIn('Never work around a block', (d / 'batch-1.md').read_text())
            items = [dict(kind='none_found', state=first[0], dimension=first[1], url='https://legislature.example.gov/code', source_title='Code',
                          result='Read the chapter; no small wireless act.'),
                     dict(kind='provision', state=first[0], dimension=first[1], url='https://blog.example.com/x', source_title='Blog')]
            (d / 'f.json').write_text(json.dumps(items))
            (d / 'f-report.json').write_text(json.dumps([dict(item=f'#0 {first[0]} x', outcome='none_found'),
                                                         dict(item=f'#1 {first[0]} x', outcome='rejected', reasons=['quote not found'])]))
            r = self.run_script(ROOT / 'scripts/pipeline/telecom_batch_review.py', d / 'f.json', '--report', d / 'f-report.json', '--plan', d / 'plan.json', '--batch', '1')
            self.assertEqual(r.returncode, 1)
            self.assertIn('quote not found', r.stdout)
            self.assertIn(f"## Unresolved planned cells ({len(plan[0]['cells']) - 1})", r.stdout)


    def test_validation_sample_is_reproducible_and_keeps_flags(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            outs = []
            for name in ('a.md', 'b.md'):
                r = self.run_script(ROOT / 'scripts/pipeline/telecom_validation_sample.py', '--out', Path(d) / name, '--rows', '4', '--answers', '2', '--flag', 'VA:dot_row_permit')
                self.assertEqual(r.returncode, 0, r.stderr)
                outs.append((Path(d) / name).read_text())
            self.assertEqual(outs[0], outs[1])
            self.assertIn('VA `dot_row_permit`', outs[0])

    def test_validation_sample_survives_flags_among_new_rows(self):
        import subprocess
        import tempfile
        base = subprocess.run(['git', 'rev-list', '--max-parents=0', 'HEAD'], capture_output=True, text=True, cwd=ROOT).stdout.split()[0]
        _, provisions, _ = tss.load()
        rows = [p for p in provisions if p['jurisdiction_type'] == 'state' and p['publication_status'] == 'published']
        flag = f"{rows[-1]['state']}:{rows[-1]['state_dimension']}"  # a recent row, so it is new since the first commit
        with tempfile.TemporaryDirectory() as d:
            r = self.run_script(ROOT / 'scripts/pipeline/telecom_validation_sample.py', '--out', Path(d) / 'a.md', '--since', base,
                                '--rows', str(len(rows)), '--answers', '0', '--flag', flag)
            self.assertEqual(r.returncode, 0, r.stderr)
            ids = re.findall(r'^### (\S+)$', (Path(d) / 'a.md').read_text(), re.M)
            self.assertEqual(sorted(ids), sorted(p['id'] for p in rows))

    def test_newest_search_entry_is_the_answer(self):
        cell = dict(status='none_found', searched=[dict(result='old blocked note'), dict(result='newer none found')])
        self.assertEqual(tss.answer(cell)['result'], 'newer none found')
        later_block = dict(status='none_found', searched=[dict(result='read it', kind='none_found'), dict(result='403 later', kind='blocked')])
        self.assertEqual(tss.answer(later_block)['result'], 'read it')
        self.assertIsNone(tss.answer(dict(searched=[])))

    def test_plan_lists_only_hosts_that_refused(self):
        self.assertTrue(tss.REFUSAL.search('robots.txt disallows retrieval'))
        self.assertTrue(tss.REFUSAL.search('returns HTTP 403 to automated clients'))
        self.assertFalse(tss.REFUSAL.search('Read the tax expenditure report; nothing applicable.'))


class Intake(unittest.TestCase):
    item = dict(kind='provision', state='WY', dimension='dot_row_permit', url='https://example.gov/rule', source_title='Rule', format='html',
                quote='A permit is required before any utility work in the right-of-way.', jurisdiction='Wyoming', jurisdiction_type='state', geoid='56',
                record_type='regulation', title='Permit required', brief='b', summary='s', locator='l', category='ROW occupancy', issuer='WYDOT',
                scope_class='general', scope_basis='x', status_reported='x', document_status='adopted')

    def run_with(self, items, text='Intro. A permit is required before any utility work in the right-of-way. End.', error=None):
        def fake(url, fmt):
            if error:
                raise error
            return dict(format='html', text=text), b'<html></html>'
        with mock.patch.object(intake, 'fetch', fake):
            return intake.run(items)

    def test_accepts_verbatim_quote_and_builds_a_state_row(self):
        [r] = self.run_with([self.item])
        self.assertEqual(r['outcome'], 'accepted')
        self.assertEqual((r['row']['state_dimension'], r['row']['publication_status'], r['row']['jurisdiction_type']), ('dot_row_permit', 'published', 'state'))

    def test_rejects_a_quote_missing_from_the_source(self):
        [r] = self.run_with([self.item], text='Different text entirely.')
        self.assertEqual((r['outcome'], r['reasons']), ('rejected', ['quote not found in the retrieved text']))

    def test_refused_fetch_becomes_a_blocked_cell(self):
        [r] = self.run_with([self.item], error=intake.net.Refused('robots.txt disallows'))
        self.assertEqual((r['outcome'], r['cell']), ('blocked', ('WY', 'dot_row_permit')))
        self.assertIn('robots.txt', r['entry']['result'])

    def test_shape_rules(self):
        bad = dict(self.item, quote=' '.join(['word'] * 26), scope_class='maybe', document_status='filed_proposal')
        errs = intake.shape(bad, ['dot_row_permit'])
        for text in ('longer than 25 words', 'unknown scope_class', 'needs hold_reason'):
            self.assertTrue(any(text in e for e in errs), text)
        self.assertIn('agency guidance cannot be document_status adopted (use agency_guidance)', intake.shape(dict(self.item, record_type='agency_guidance'), ['dot_row_permit']))
        self.assertIn('adopted provision needs an https URL', intake.shape(dict(self.item, url='http://example.gov/rule'), ['dot_row_permit']))
        local = dict(self.item, jurisdiction_type='county')
        self.assertIn('local provision must not carry a state dimension', intake.shape(local, ['dot_row_permit']))
        self.assertTrue(intake.shape(dict(kind='none_found', state='WY', url='https://x.gov', source_title='t'), ['dot_row_permit']))

    def test_two_items_from_one_new_source_share_one_archive(self):
        second = dict(self.item, quote='A permit is required', title='Second')
        a, b = self.run_with([self.item, second])
        self.assertEqual((a['outcome'], b['outcome']), ('accepted', 'accepted'))
        self.assertEqual(a['row']['source_id'], b['row']['source_id'])
        self.assertIsNotNone(a['source'][2])
        self.assertIsNone(b['source'][2])

    def test_scope_rule_matches_the_collector(self):
        dc = dict(self.item, scope_class='data_center_specific')
        [r] = self.run_with([dc])
        self.assertEqual(r['outcome'], 'rejected')
        [r] = self.run_with([dc], text='Data center rules. A permit is required before any utility work in the right-of-way.')
        self.assertEqual(r['outcome'], 'accepted')
        [r] = self.run_with([dict(self.item, quote='A permit is required for each data center.')], text='A permit is required for each data center.')
        self.assertEqual(r['outcome'], 'rejected')

    def test_applying_twice_does_not_duplicate_rows(self):
        _, provisions, sources = tss.load()
        p = next(p for p in provisions if sources.get(p['source_id']))
        again = dict(self.item, url=sources[p['source_id']]['url'], quote=p['evidence'])
        dup = dict(self.item, title='Same quote twice')
        a, b, c = self.run_with([again, self.item, dup])
        self.assertEqual([r['outcome'] for r in (a, b, c)], ['rejected', 'accepted', 'rejected'])
        self.assertIn('already in the collection', a['reasons'][0])

    def test_blocked_entry_does_not_repeat_unverified_research(self):
        [r] = self.run_with([dict(self.item, summary='UNVERIFIED CLAIM')], error=intake.net.Refused('HTTP 403'))
        self.assertNotIn('UNVERIFIED CLAIM', r['entry']['result'])

    def test_replaces_withdraws_earlier_answers(self):
        registry = {'states': {'XX': {'cells': {'d': {'status': 'none_found', 'searched': [{'result': 'old', 'kind': 'none_found'}]}}}}}
        entry = {'result': 'new', 'kind': 'blocked'}
        intake.merge_cells([dict(outcome='blocked', cell=('XX', 'd'), entry=entry)], registry)
        self.assertEqual(registry['states']['XX']['cells']['d']['status'], 'none_found')
        intake.merge_cells([dict(outcome='blocked', cell=('XX', 'd'), entry=entry, replaces=True)], registry)
        self.assertEqual(registry['states']['XX']['cells']['d'], {'status': 'blocked', 'searched': [entry]})

    def test_fetch_retries_over_curl_and_keeps_a_real_refusal(self):
        calls = []

        def get(url, transport='urllib'):
            calls.append(transport)
            if transport == 'urllib':
                raise intake.net.Refused('robots.txt unreachable over urllib')
            return b'<p>Text</p>'
        with mock.patch.object(intake.net, 'get', get):
            rec, _ = intake.fetch('https://x.gov/a', 'html')
        self.assertEqual((calls, rec['text']), (['urllib', 'curl'], 'Text'))

        def refuse(url, transport='urllib'):
            raise intake.net.Refused(f'robots.txt disallows ({transport})')
        with mock.patch.object(intake.net, 'get', refuse), self.assertRaisesRegex(intake.net.Refused, 'urllib'):
            intake.fetch('https://x.gov/a', 'html')
        calls.clear()

        def forbidden(url, transport='urllib'):
            calls.append(transport)
            raise intake.HTTPError(url, 403, 'Forbidden', None, None)
        with mock.patch.object(intake.net, 'get', forbidden), self.assertRaises(intake.HTTPError):
            intake.fetch('https://x.gov/a', 'html')
        self.assertEqual(calls, ['urllib'])

    def test_filed_proposal_is_held(self):
        [r] = self.run_with([dict(self.item, document_status='filed_proposal', hold_reason='Draft')])
        self.assertEqual(r['row']['publication_status'], 'held')


class Validation(unittest.TestCase):
    def test_an_edit_puts_a_checked_row_back_in_the_queue(self):
        row = provision(summary='Old.')
        book = {row['id']: [dict(date='2026-12-07', checker='x', verdict='CONFIRMED', note='', sha=ledger.fingerprint(row))]}
        self.assertTrue(ledger.checked(book, row['id'], row))
        self.assertFalse(ledger.checked(book, row['id'], dict(row, summary='New.')))
        src = dict(url='https://x.gov/a', title='T', text_sha256='abc')
        book_src = {row['id']: [dict(verdict='CONFIRMED', sha=ledger.fingerprint(row, src))]}
        self.assertTrue(ledger.checked(book_src, row['id'], row, src))
        for k in ('url', 'title', 'text_sha256'):
            self.assertFalse(ledger.checked(book_src, row['id'], row, dict(src, **{k: 'changed'})))
        for field in ('scope_basis', 'geoid', 'hold_reason'):
            self.assertFalse(ledger.checked(book, row['id'], dict(row, **{field: 'changed'})))
        self.assertFalse(ledger.checked({}, row['id'], row))
        unapplied = {row['id']: [dict(verdict='CHANGE', sha=ledger.fingerprint(row))]}
        self.assertFalse(ledger.checked(unapplied, row['id'], row))
        unapplied[row['id']][0]['applied'] = 'summary corrected'
        self.assertTrue(ledger.checked(unapplied, row['id'], row))
        answer = dict(status='none_found', searched=[dict(date='2026-12-07', result='r')])
        book = {'XX d': [dict(verdict='CONFIRMED', sha=ledger.fingerprint(answer))]}
        self.assertTrue(ledger.checked(book, 'XX d', answer))
        self.assertFalse(ledger.checked(book, 'XX d', dict(answer, status='blocked')))

    def test_removal_keeps_a_source_other_telecom_data_cites(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); d = root / 'data/telecom'; (d / 'text').mkdir(parents=True)
            for sid in ('shared', 'alone'):
                (d / f'text/{sid}.json').write_text('{}')
            (d / 'sources.json').write_text(json.dumps({sid: dict(title=sid, text_path=f'data/telecom/text/{sid}.json') for sid in ('shared', 'alone')}))
            (d / 'provisions.json').write_text(json.dumps([dict(id='a', source_id='shared'), dict(id='b', source_id='alone')]))
            (d / 'coverage.json').write_text(json.dumps([dict(id='county', source_id='shared')]))
            v = root / 'v.json'
            v.write_text(json.dumps([dict(entry='a', verdict='REMOVE'), dict(entry='b', verdict='REMOVE')]))
            with mock.patch.object(apply_verdicts, 'D', d), mock.patch.object(apply_verdicts, 'R', root), \
                    mock.patch('sys.argv', ['x', str(v), '--apply']), mock.patch('builtins.print'):
                apply_verdicts.main()
            self.assertEqual(list(json.loads((d / 'sources.json').read_text())), ['shared'])
            self.assertEqual(((d / 'text/shared.json').exists(), (d / 'text/alone.json').exists()), (True, False))

    def test_apply_plan_edits_removes_and_leaves_answers_to_intake(self):
        rows = [provision(id='a', summary='Old.'), provision(id='b')]
        verdicts = [dict(entry='a', verdict='CHANGE', changes=dict(summary='New.')), dict(entry='b', verdict='REMOVE'),
                    dict(entry='XX d', verdict='CHANGE', changes=dict(result='r')), dict(entry='a', verdict='CHANGE', changes=dict(evidence='q')),
                    dict(entry='b', verdict='REMOVE', skip='reviewer disagrees')]
        edits, removals, left = apply_verdicts.plan(verdicts, rows, {})
        self.assertEqual([(p['id'], k, new) for p, k, _, new in edits], [('a', 'summary', 'New.')])
        self.assertEqual([p['id'] for p in removals], ['b'])
        self.assertEqual([e for e, _ in left], ['XX d', 'a'])
        _, _, left = apply_verdicts.plan([dict(entry='a', verdict='CHANGE', changes=dict(source_title='T'))], rows, {})
        self.assertIn('other rows also cite', left[0][1])

    def test_live_check_tells_a_changed_text_from_a_relayout(self):
        rows = [dict(id='a', evidence='shall obtain a permit'), dict(id='b', evidence='fee of $20 per year')]
        page = lambda text: (lambda url, fmt: dict(format='html', text=text))
        src = dict(url='https://x.gov', format='html')
        self.assertEqual(live.check(src, rows, page('You shall  obtain a permit. A fee of $20 per year.'))['status'], 'ok')
        r = live.check(src, rows, page('You shall obtain a permit. A fee of $20 per-year.'))
        self.assertEqual((r['status'], r['relaid']), ('relaid', ['b']))
        r = live.check(src, rows, page('You shall obtain a permit. A fee of $25 per year.'))
        self.assertEqual((r['status'], r['missing']), ('changed', ['b']))

        self.assertEqual(live.check(src, rows, page('Loading...'), archived_chars=5000)['status'], 'unreadable')

        def refuse(url, fmt):
            raise live.net.Refused('robots.txt disallows')
        self.assertEqual(live.check(src, rows, refuse)['status'], 'refused')


if __name__ == '__main__':
    unittest.main()
