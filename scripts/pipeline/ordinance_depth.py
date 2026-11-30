"""Ordinance depth: dated editions, target coverage, the moratorium register, pending changes and source-change review.

Runs after build.py (reads output/rules.json). Writes output/ordinance/. Nothing here changes a research row or
its review pin: the moratorium register, pending queue and edition links are separate inputs in data/ordinance/.

- Editions: adopted, effective, expires, ordinance number and supersedes for every rule, each either a value with
  its basis or the literal ``unknown``. A blank is never exported.
- Target coverage: every jurisdiction in data/ordinance/targets.csv gets a status. Coverage is "N of M targets".
- Moratoria: one row per action (adoption, extension, amendment, expiry, repeal, replacement), each tied to an
  archived source whose text contains the quoted evidence. An unverified action is kept but marked held.
- Pending: drafts, hearings and agenda items that could change a provision. Never published as law.
- Review queue: a published rule whose archived source changed since its pin gets a passage-level diff.
"""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # scripts/ on the import path
import csv, difflib, json, re
from collections import Counter, defaultdict
import lib.discovery as c

R = c.R
D = R / 'data/ordinance'
O = c.OUT / 'ordinance'
UNKNOWN = 'unknown'
PUBLISHED = ('snapshot_match', 'visual_source_check')
DATE = re.compile(r'\d{4}-\d{2}-\d{2}')
ORD = re.compile(r'\b(?:Ordinance|Ord\.)\s*(?:No\.?\s*)?(\d[\w.\-–]*\w)|\b(\d{2}-O-\d{3,5}|O-\d{2,3}-\d{2})\b')
ACTIONS = ('adopt', 'extend', 'amend', 'expire', 'repeal', 'replace')
INSTRUMENT_STATUSES = ('signed or recorded', 'adoption reported by issuer', 'proposed or unsigned')
TARGET_STATUSES = ('pathway_table', 'partial', 'no_dc_provision_found', 'no_zoning_authority', 'blocked', 'pending_only', 'not_reviewed')
DC_SPECIFIC = ('data_center_specific', 'high_energy_facility')


def read_csv(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields=None):
    fields = fields or list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else '' if v is None else v for k, v in r.items()})


def source_text(url):
    rec = c.read(c.INDEX, {}).get(c.address(url), {})
    t = c.CACHE / (str(rec.get('sha256')) + '.txt')
    return (rec.get('sha256'), c.norm(t.read_text())) if rec.get('sha256') and t.exists() else (None, '')


def is_pause(r):
    """The rule is the temporary measure itself: a moratorium or pause topic, or a reviewed temporary-pause pathway."""
    return bool(re.search(r'morator|pause', r.get('topic', ''), re.I)) or any(p.get('path') == 'temporary pause' for p in r.get('pathways', []))


def editions(rules, register, links):
    """One edition row per rule. Values come from the reviewed research row, then the moratorium register, then
    the locator (ordinance number only). Anything else is ``unknown``."""
    ends = {}
    for m in register:
        for rid in m['rule_ids']:
            ends[rid] = (m['end'], m['measure_id'])
    out = []
    for r in rules:
        link = links.get(r['id'], {})
        row = dict(rule_id=r['id'], state=r['state'], jurisdiction=r['jurisdiction'], published=r['check'] in PUBLISHED)
        for k in ('adopted', 'effective', 'expires'):
            v = r.get(k)
            row[k], row[k + '_basis'] = (v, 'research row') if v else (UNKNOWN, '')
        # A measure can also link the standing requirement it suspends (Reno's conditional use permit). Only the pause
        # provision itself takes the measure's end date; the standing requirement does not expire with it.
        if row['expires'] == UNKNOWN and r['id'] in ends and is_pause(r) and DATE.fullmatch(ends[r['id']][0] or ''):
            row['expires'], row['expires_basis'] = ends[r['id']][0], 'moratorium register ' + ends[r['id']][1]
        number = link.get('ordinance_no') or r.get('ordinance_no')
        found = ORD.search(r['locator']) if not number else None
        row['ordinance_no'], row['ordinance_no_basis'] = (number, 'edition register' if link.get('ordinance_no') else 'research row') if number else (found[1] or found[2], 'parsed from locator') if found else (UNKNOWN, '')
        row['supersedes'], row['supersedes_basis'] = (link['supersedes'], link.get('basis', 'edition register')) if link.get('supersedes') else (UNKNOWN, '')
        out.append(row)
    return out


def load_register(rules):
    """Validate the moratorium register; verify each action's quote against its archived source."""
    data = c.read(D / 'moratoria.json', {'as_of': None, 'measures': []})
    ids = {r['id']: r for r in rules}
    seen, measures, actions = set(), [], []
    for m in data['measures']:
        if m['measure_id'] in seen:
            raise ValueError('Duplicate moratorium measure: ' + m['measure_id'])
        seen.add(m['measure_id'])
        if set(m['rule_ids']) - set(ids):
            raise ValueError('Moratorium names unknown rule: ' + m['measure_id'])
        if m['dc_specific'] not in (True, False, 'broader'):
            raise ValueError('dc_specific must be true, false or "broader": ' + m['measure_id'])
        if not m['actions'] or m['actions'][0]['action'] != 'adopt':
            raise ValueError('First action must be the adoption: ' + m['measure_id'])
        for i, a in enumerate(m['actions']):
            if a['action'] not in ACTIONS:
                raise ValueError('Unknown moratorium action: ' + m['measure_id'])
            for k in ('date', 'ends'):
                v = a.get(k, UNKNOWN)
                if not (v == UNKNOWN or DATE.fullmatch(v) or re.fullmatch(r'open as of \d{4}-\d{2}-\d{2}', v)):
                    raise ValueError(f'{k} must be a date, "open as of <date>" or "unknown": ' + m['measure_id'])
            if len(a['evidence'].split()) > 25:
                raise ValueError('Moratorium quote longer than 25 words: ' + m['measure_id'])
            if a.get('instrument_status') not in INSTRUMENT_STATUSES:
                raise ValueError('instrument_status must be one of ' + ', '.join(INSTRUMENT_STATUSES) + ': ' + m['measure_id'])
            sha, text = source_text(a['url'])
            verified = bool(text) and c.norm(a['evidence']) in text
            # A matched quote from a draft shows what was proposed, not that it was adopted.
            check = ('held: proposed or unsigned instrument' if a['instrument_status'] == 'proposed or unsigned' else 'source_match') if verified \
                else 'held: quote not matched in archived source' if sha else 'held: source not archived'
            actions.append(dict(measure_id=m['measure_id'], sequence=i + 1, state=m['state'], jurisdiction=m['jurisdiction'], **a,
                                source_sha256=sha, check=check))
        mine = [a for a in actions if a['measure_id'] == m['measure_id']]
        ok = [a for a in mine if a['check'] == 'source_match']
        start = next((a['date'] for a in ok if a['action'] == 'adopt' and a['date'] != UNKNOWN), UNKNOWN)
        last = next((a for a in reversed(ok) if a.get('ends', UNKNOWN) != UNKNOWN), None)
        end = last['ends'] if last else UNKNOWN
        measures.append(dict(measure_id=m['measure_id'], state=m['state'], jurisdiction=m['jurisdiction'], rule_ids=m['rule_ids'],
                             covered_use=m['covered_use'], dc_specific=m['dc_specific'], start=start, end=end,
                             extensions=sum(a['action'] == 'extend' for a in ok), status_as_of=m['status_as_of'], status=m['status'],
                             replaced_by=m.get('replaced_by', ''), verified_actions=len(ok), held_actions=len(mine) - len(ok),
                             complete=start != UNKNOWN and end != UNKNOWN))
    return data.get('as_of'), measures, actions


def place_key(state, name, kind=None):
    """(state, kind, base name). Kind keeps a county, township or state record from matching a city of the same name."""
    head = name.split('(')[0].lower()
    if not kind:
        kind = 'state' if '(state' in name.lower() else 'county' if 'county' in head or 'parish' in head else 'township' if 'township' in head else 'municipal'
    kind = {'city': 'municipal', 'town': 'municipal', 'village': 'municipal', 'borough': 'municipal', 'parish': 'county'}.get(kind, kind)
    n = re.sub(r'\b(?:city|town|township|village|county|parish|borough|of|metropolitan|government|and|the|state)\b', ' ', head)
    return state, kind, ' '.join(re.sub(r'[^a-z ]', ' ', n).split())


def tracker_crosswalk(measures, targets):
    """Match register measures to the companion policy tracker by state and jurisdiction name.

    The tracker is a reference and a lead list, never evidence: a date disagreement is flagged for review, and
    tracker moratoria with no register entry are listed as research leads."""
    t = c.read(D / 'tracker_moratoria.json', {'records': []})
    link = t.get('deep_link', '')
    by_place = defaultdict(list)
    for r in t['records']:
        by_place[place_key(r.get('state_code', 'US'), r['jurisdiction'], r.get('jurisdiction_type'))].append(r)
    matched = set()
    for m in measures:
        hits = by_place.get(place_key(m['state'], m['jurisdiction']), [])
        matched |= {h['id'] for h in hits}
        m['tracker_ids'] = [h['id'] for h in hits]
        m['tracker_links'] = [link.format(id=h['id']) for h in hits]
        dates = {h.get('enacted_date') for h in hits if h.get('enacted_date')}
        m['tracker_date_check'] = ('no tracker record' if not hits else 'no tracker date' if not dates or m['start'] == UNKNOWN
                                   else 'agrees' if m['start'] in dates else 'differs: register ' + m['start'] + ', tracker ' + ', '.join(sorted(dates)))
    target_keys = {place_key(x['state'], x['name'], {'place': 'municipal'}.get(x['layer'], x['layer'])) for x in targets}
    leads = [dict(tracker_id=r['id'], state=r.get('state_code', 'US'), jurisdiction=r['jurisdiction'], status=r['status'], enacted_date=r.get('enacted_date'),
                  in_target_list=place_key(r.get('state_code', 'US'), r['jurisdiction'], r.get('jurisdiction_type')) in target_keys, tracker_link=link.format(id=r['id']), tracker_source_url=r.get('source_url'))
             for r in t['records'] if r['id'] not in matched and r['status'] == 'enacted']
    leads.sort(key=lambda x: (not x['in_target_list'], x['state'], x['jurisdiction']))
    return dict(source=t.get('source'), generated_at=t.get('generated_at'), source_sha256=t.get('source_sha256'), records=len(t['records']),
                matched_measures=sum(bool(m['tracker_ids']) for m in measures), leads=leads)


def target_coverage(rules, dispositions):
    targets = read_csv(D / 'targets.csv')
    by_geoid = defaultdict(list)
    for r in rules:
        if r['check'] in PUBLISHED and r['map_geoid'] and r['scope_class'] in DC_SPECIFIC:
            by_geoid[r['map_geoid']].append(r)
    out = []
    for t in targets:
        rr = by_geoid.get(t['geoid'], [])
        paths = [p for r in rr for p in r['pathways']]
        d = dispositions.get(t['target_id'], {})
        if paths:
            status, reason = 'pathway_table', f'{len(paths)} reviewed pathway rows from {len({r["id"] for r in rr if r["pathways"]})} rules'
        elif rr:
            status, reason = 'partial', f'{len(rr)} published data-center rules; no coded zoning pathway'
        else:
            status, reason = d.get('status', 'not_reviewed'), d.get('reason', 'No published data-center rule and no recorded review')
            if status in ('pathway_table', 'partial'):
                # A review that found rules does not cover the target until those rules pass the source check.
                status, reason = 'blocked', 'Researched rules are held (source not retrievable by the pipeline): ' + reason
        if status not in TARGET_STATUSES:
            raise ValueError('Unknown target status: ' + t['target_id'])
        out.append(dict(t, status=status, reason=reason, dc_rules=len(rr), pathway_rows=len(paths),
                        rule_ids=[r['id'] for r in rr], sources_checked=d.get('sources_checked', []), reviewed=d.get('reviewed', '')))
    return out


def review_queue(rules):
    """Every pinned rule whose source bytes differ from the pinned bytes, with a passage diff where text allows one.

    The build's check does not decide membership. A refreshed source can be held as passage_not_matched, as
    scan_needs_review (an image-only PDF) or as an integrity failure before its pin is ever compared, and each of
    those still means a reviewed rule now rests on different bytes."""
    pins = c.read(R / 'data/review_pins.json', {})
    seen = {}
    history = c.OUT / 'fetch_history.jsonl'
    if history.exists():
        for line in history.read_text().splitlines():
            h = json.loads(line)
            if h.get('sha256'):
                seen.setdefault(h['sha256'], h.get('fetched_at'))
    items = []
    for r in rules:
        pin = pins.get(r['id'])
        if not pin or not r.get('sha256') or pin['sha256'] == r['sha256']:
            continue
        old, new = c.CACHE / (pin['sha256'] + '.txt'), c.CACHE / (r['sha256'] + '.txt')
        item = dict(rule_id=r['id'], url=r['url'], check=r['check'], pinned_sha256=pin['sha256'], current_sha256=r['sha256'], pinned_fetched_at=seen.get(pin['sha256']), fetched_at=r.get('fetched_at'))
        if r['check'] == 'scan_needs_review':
            item['diff'] = None
            item['note'] = 'The current copy is a scan with no text layer, so no passage diff can be made; compare the page images with the pinned edition.'
        elif old.exists() and new.exists():
            a, b = c.norm(old.read_text()), c.norm(new.read_text())
            q = c.norm(r['evidence'])
            item['quote_in_current'] = q in b
            i = a.find(q)
            window = lambda s, at: re.split(r'(?<=[.;:])\s+', s[max(0, at - 1200):at + 1200]) if at >= 0 else []
            j = b.find(q) if q in b else b.find(q[:40])
            item['diff'] = list(difflib.unified_diff(window(a, i), window(b, j), 'pinned', 'current', lineterm='', n=1))[:80]
        else:
            item['diff'] = None
            item['note'] = 'Pinned text not in the evidence cache; compare by refetching the pinned edition.'
        items.append(item)
    return items


def main():
    O.mkdir(parents=True, exist_ok=True)
    rules = c.read(c.OUT / 'rules.json', [])
    as_of, measures, actions = load_register(rules)
    links = c.read(D / 'editions.json', {})
    if set(links) - {r['id'] for r in rules}:
        raise ValueError('Edition register names unknown rule')
    ed = editions(rules, measures, links)
    dispositions = {d['target_id']: d for d in c.read(D / 'target_reviews.json', [])}
    cov = target_coverage(rules, dispositions)
    tracker = tracker_crosswalk(measures, read_csv(D / 'targets.csv'))
    pending = c.read(D / 'pending.json', [])
    for p in pending:
        if p.get('status') == 'adopted' or not p.get('url') or p.get('stage') not in ('draft', 'hearing scheduled', 'agenda item', 'introduced', 'planning commission recommendation', 'tabled'):
            raise ValueError('Pending item must be an unadopted stage with a source: ' + str(p.get('id')))
    queue = review_queue(rules)
    write_csv(O / 'editions.csv', ed)
    write_csv(O / 'target_coverage.csv', cov)
    write_csv(O / 'moratoria.csv', measures)
    write_csv(O / 'moratorium_actions.csv', actions)
    if pending:
        write_csv(O / 'pending_changes.csv', pending)
    write_csv(O / 'tracker_moratorium_leads.csv', tracker['leads'])
    dated = lambda k: sum(e[k] != UNKNOWN for e in ed if e['published'])
    status = Counter(t['status'] for t in cov)
    done = sum(t['status'] in ('pathway_table', 'no_dc_provision_found', 'no_zoning_authority') for t in cov)
    summary = dict(
        targets=dict(denominator=len(cov), cutoff=cov[0]['cutoff'] if cov else None, status_counts=dict(sorted(status.items())),
                     with_pathway_table=status['pathway_table'], with_any_dc_rule=status['pathway_table'] + status['partial'],
                     completed_or_explained=done,
                     statement=f"{status['pathway_table']} of {len(cov)} target jurisdictions have a reviewed data-center pathway table; {done} of {len(cov)} have a table or a recorded reason none applies."),
        editions=dict(published=sum(e['published'] for e in ed), adopted=dated('adopted'), effective=dated('effective'), expires=dated('expires'), ordinance_no=dated('ordinance_no'), supersedes=dated('supersedes')),
        moratoria=dict(as_of=as_of, measures=len(measures), complete=sum(m['complete'] for m in measures), actions=len(actions),
                       verified_actions=sum(a['check'] == 'source_match' for a in actions), dc_specific=dict(Counter(str(m['dc_specific']) for m in measures))),
        pending=len(pending), review_queue=len(queue),
        tracker=dict(records=tracker['records'], matched_measures=tracker['matched_measures'], enacted_leads=len(tracker['leads']),
                     leads_in_targets=sum(l['in_target_list'] for l in tracker['leads']),
                     date_checks=dict(Counter(m['tracker_date_check'].split(':')[0] for m in measures))))
    c.dump(O / 'summary.json', summary)
    c.dump(O / 'review_queue.json', queue)
    c.dump(O / 'moratoria.json', dict(as_of=as_of, measures=measures, actions=actions, tracker=dict((k, v) for k, v in tracker.items() if k != 'leads')))
    print(summary['targets']['statement'])
    print('editions (published rows with a value):', summary['editions'])
    print('moratoria:', summary['moratoria'], '| pending', len(pending), '| review queue', len(queue))


if __name__ == '__main__':
    main()
