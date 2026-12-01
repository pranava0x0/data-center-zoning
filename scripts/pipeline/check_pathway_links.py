"""Guard the reviewed pathway crosswalk separately from the parent source pin."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # scripts/ on the import path
import argparse, csv, json
import lib.discovery as c
P=c.R/'data/pathway_review_fingerprints.json'
LOG=c.R/'data/pathway_review_log.json'
# Reviewed vocabulary. 'silent' means the full use table and legend were read and the district does not list the
# use; it is never inferred from a search miss. Jurisdiction-specific labels (provisional use permit) stay as written.
PATHS={'permitted use','special exception','special use permit','conditional use permit','conditional use','planned development',
 'rezoning','conditional district rezoning','provisional use permit','prohibited','temporary pause','silent'}
def records():
 rules={r['id']:r for r in c.read(c.OUT/'rules.json',[])};by_id={};held=[]
 with (c.R/'data/pathways.csv').open() as fp:
    for p in csv.DictReader(fp):
        rid=p.pop('rule_id');r=rules[rid]
        if r['check'] not in ('snapshot_match','visual_source_check'):held.append(rid);continue
        if not all(p[k].strip() for k in ('path','district_or_area','qualifier')):raise ValueError('Incomplete zoning pathway: '+rid)
        if p['path'] not in PATHS:raise ValueError('Unknown zoning pathway '+repr(p['path'])+': '+rid)
        # An empty trigger is not part of the fingerprint, so adding the column did not reopen every reviewed row.
        if not p.get('trigger','').strip():p.pop('trigger',None)
        z=by_id.setdefault(rid,dict(source_url=r['url'],source_sha256=r['sha256'],locator=r['locator'],paths=[]))
        if p in z['paths']:raise ValueError('Duplicate pathway: '+rid)
        z['paths'].append(p)
 for z in by_id.values():z['paths'].sort(key=lambda p:(p['path'],p['district_or_area'],p['qualifier']))
 return by_id,held
def run(initial=False,accept=(),reason=''):
 by_id,held=records();current={k:c.digest(json.dumps(v,sort_keys=True,ensure_ascii=False).encode()) for k,v in by_id.items()}
 if initial:
    if P.exists():raise ValueError('Baseline already exists. Review changed rows individually before updating their fingerprints.')
    c.dump(P,current)
 expected=c.read(P,{})
 if accept:
    if not reason.strip():raise ValueError('--accept needs --reason describing the review')
    unknown=set(accept)-set(current)
    if unknown:raise ValueError('Not a published pathway rule: '+', '.join(sorted(unknown)))
    log=c.read(LOG,[])
    for rid in sorted(accept):
        log.append(dict(rule_id=rid,previous=expected.get(rid),accepted=current[rid],reason=reason,date=c.now()[:10]))
        expected[rid]=current[rid]
    c.dump(P,expected);c.dump(LOG,log)
 if expected!=current:raise ValueError('Pathway, issuer source, or citation changed: '+', '.join(sorted(k for k in set(expected)|set(current) if expected.get(k)!=current.get(k))))
 c.dump(c.OUT/'pathway_evidence.json',dict(published=by_id,held_rule_ids=sorted(set(held)),held_entries=len(held)))
 print(sum(len(z['paths']) for z in by_id.values()),'source-linked zoning pathways;',len(held),'rows attached to withheld sources')
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--initial',action='store_true')
 p.add_argument('--accept',nargs='+',default=(),help='Rule IDs whose changed pathways were reviewed; logged with --reason')
 p.add_argument('--reason',default='');a=p.parse_args();run(a.initial,a.accept,a.reason)
