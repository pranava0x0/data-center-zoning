"""Write the handoff from the UAT, COMPASS, coverage and byte-audit outputs."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))  # scripts/ on the import path
import csv, hashlib
import lib.discovery as c
def main():
 def j(name):return c.read(c.OUT/(name+'.json'),{})
 tc=j('telecom/release');published_tc=sum(r['publication_status']=='published' for r in tc['provisions']);held_tc=len(tc['provisions'])-published_tc
 release=c.read(c.R/'_site/downloads/schema.json',{})['release']
 qa=j('uat');geo=j('national_scope_check');checks=j('compass_crosscheck');f=j('federal_summary');h=j('permit_history_summary');rule=j('validation');mat=j('receipts/materialization')
 assert qa['passed'] and not qa['errors'] and checks['check']=='pass' and not checks['errors'] and geo['local_first_pass_complete']
 # Each browser profile must have loaded exactly the bytes in the finalized standalone HTML.
 size=(c.R/'viewer/index.html').stat().st_size
 assert qa.get('standalone_sha256')==hashlib.sha256((c.R/'viewer/index.html').read_bytes()).hexdigest(), 'Browser report describes different standalone bytes; run make uat'
 for v in qa['profiles'].values():assert v['coldAssetBytes']==size, 'Browser report describes a different build; run make uat'
 assert mat['history_records_with_matched_bytes']==h['rows'] and not mat['unmatched_hashes']
 with (c.OUT/'priority_local_backlog.csv').open() as fp:backlog=len(list(csv.DictReader(fp)))
 buckets={k:sum(x.get(k,0) for x in h['permit_status_counts'].values()) for k in ('active','historical','unconfirmed')}
 dest=f"""# Atlas release checks · {release}

[Open the standalone atlas](../viewer/index.html) · [Federal records](../viewer/federal.html) · [Local follow-up queue](../output/priority_local_backlog.csv)

| What the atlas counts | Records |
|---|---:|
| Published rules and official permitting requirements | {rule['default_visible_count']:,} |
| Ordinance candidates withheld from default results | {rule['held_count']:,} |
| Dated or explicitly undated project history records | {h['rows']:,} |
| Distinct permit keys | {sum(buckets.values()):,} ({buckets['active']:,} active, {buckets['historical']:,} historical, {buckets['unconfirmed']:,} current status unconfirmed) |
| Federal records already included in history | {f['events']:,} |
| Distinct federal permit keys already included above | {sum(f['distinct_permits'].values()):,} |
| Published fiber/telecom requirements (separate collection) | {published_tc:,} |
| Held fiber/telecom research | {held_tc:,} |
| Telecom instruments / applications | {len(tc['instruments']):,} |
| Telecom dated actions | {len(tc['events']):,} |
| Saved checksums recomputed from local files | {mat['matched_files']:,} of {mat['unique_receipt_hashes']:,} |

The [COMPASS cross-check](../output/compass_crosscheck.json) reconciles {checks['upstream_feature_rows']:,} feature rows across five upstream releases. No history, facility or agency-action count should be read as the number of active data centers. [How a row is cited](evidence-receipts.md).

**Telecom coverage.** Virginia source checks are {tc['coverage_summary']['virginia']['numerator']}/{tc['coverage_summary']['virginia']['denominator']} ({tc['coverage_summary']['virginia']['percent']}%) against the pinned 2022 government/VDOT baseline. The original pilot is {tc['coverage_summary']['pilot']['numerator']}/{tc['coverage_summary']['pilot']['denominator']} ({tc['coverage_summary']['pilot']['percent']}%). These are source-review measures, not ordinance or history completeness. Leesburg charter review is partial; permit-process access remains blocked. Data-center history is through {h['as_of']}; the telecom baseline snapshot is {tc['as_of']}, with later additions carrying individual source-capture dates. Source currency varies. [Virginia authority follow-up queue](../output/telecom/authority_coverage.csv).

**Geographic limits.** The first pass reconciled {geo['geographies']:,} geographic entries and {geo['government_units']:,} government units across 50 states, DC and the five inhabited territories. Some are overlapping geographies, statistical places or special districts. {backlog} leading county, city or township entries have no matched action in our reviewed local registers. [State-by-state counts](national-progress.md) distinguish local provisions, statewide requirements and federal records.

**Browser results.** {len(qa['checks']):,} passing assertions. Cold-open measurements are from local Chrome on the test machine, not cellular or production-network benchmarks. The single-file download was {size/1e6:.2f} MB. Tests also opened an isolated copy without its neighboring files.

| Viewport | Cold open | Filter change | Local history |
|---|---:|---:|---:|
"""
 for name,v in qa['profiles'].items():dest+=f"| {name} | {v['coldReadyMs']} ms | {v['filterMs']} ms | {v['localHistoryMs']} ms |\n"
 dest+='\n| Task | Maximum actions / swipes / navigations across measured viewports |\n|---|---:|\n'
 for k,name in [('firstRule','Read first rule'),('botetourtFinding','Find the Botetourt zoning rule'),('evidence','Read cited evidence'),('primarySource','Open the government source'),('localPermitHistory','Switch to local permit history')]:
    samples=[v['journeys'][k] for v in qa['profiles'].values() if k in v['journeys']]
    if samples:dest+='| '+name+' | '+' / '.join(str(max(x[field] for x in samples)) for field in ('actions','swipes','navigations'))+' |\n'
 audit=j('audit/2026-12-18')
 if audit:
    dest+='\n**Independent accuracy audit.** Frozen sample: '+str(audit['sample_size'])+' entries; '+', '.join(k.replace('_',' ')+': '+str(v) for k,v in sorted(audit['outcomes'].items()))+'. Source checks and accuracy measurements are separate. [Audit page](../viewer/accuracy.html) · [Review protocol](accuracy-audit.md).\n'
 research=j('research/national-status')
 if research:
    dest+=f"\n**Exhaustive research.** {research['exhaustive_area_count']}/{research['area_count']} areas established exhaustive. Geographic presence and cached replay do not close local ordinance or permit research. [National reconciliation](../output/research/national-status.json) · [Territory source pass](2026-12-19-territory-source-review.md).\n"
 interchange=j('compass/data-center-interchange')
 if interchange:
    dest+=f"\n**COMPASS interchange.** {interchange['exported_outputs']} numeric candidate outputs validate against the pinned {interchange['contract_tag']} schema."
    upstream=j('research/compass-upstream-smoke')
    if upstream and upstream['passed']:
       dest+=f" The actual upstream structured-data finalizer preserves all {upstream['output_rows']} candidates and their source excerpts. [Finalizer check](../output/research/compass-upstream-smoke.json)."
    dest+=' Independent legal review, LLM extraction and hosted viewer ingestion remain unproven. [Contract and limitations](compass-interchange.md) · [Comparison viewer](../viewer/explorer.html).\n'
 replay=j('research/snapshot-replay')
 if replay and replay['passed']:
    artifacts='release ZIP and standalone viewer' if replay.get('standalone_byte_identical') else 'release ZIP'
    dest+=f'\n**Snapshot repeatability.** An isolated working-tree copy without the ignored evidence cache, with Python network connections blocked, rebuilt a byte-identical {artifacts}. [Recorded result](../output/research/snapshot-replay.json) · [Repeat script](../scripts/review/snapshot_replay.py). This checks packaging rather than exhaustive research.\n'
 companion=j('research/companion-noise-review')
 if companion and not companion['integration_ready']:
    dest+='\n**Companion model review.** Three noise-engine integration checks fail at the reviewed companion revision. Its uncited presets remain outside legal-feature exports. [Review findings](2026-12-18-antigravity-noise-review.md) · [Recorded checks](../output/research/companion-noise-review.json).\n'
 elif companion:
    dest+='\n**Companion model repair.** The three reproduced numeric-engine regressions pass at the recorded repair revision. Shared synthetic fixtures and the companion test suite also pass. Presets are explicitly illustrative; no adopted legal preset or measured acoustic accuracy has been validated. [Review and repair](2026-12-18-antigravity-noise-review.md) · [Recorded checks](../output/research/companion-noise-review.json).\n'
 dest+='\n[All browser journeys and measured interaction budgets](../output/uat.json) · [Repeat the build](../Makefile) · [Token and storage estimates](scale.md).\n'
 (c.R/'docs/release-checks.md').write_text(dest)
if __name__=='__main__':main()
