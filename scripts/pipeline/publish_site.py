"""Build an allowlisted GitHub Pages artifact and versioned, checksummed dataset downloads.

Uses saved, reviewed outputs. No private session files or the research cache enter the site.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import csv
import hashlib
import html
import json
import re
import shutil
import zipfile
from collectors.virginia.statewide.telecom_right_of_way import csv_write
from pipeline.audit_score import write_report
from pipeline.national_research_status import build as research_status
from pipeline.export_compass_contract import export as compass_interchange
from pipeline.build_explorer import render as render_explorer

R = Path(__file__).resolve().parents[2]
SITE = R / '_site'
BASE = 'https://pranava0x0.github.io/data-center-zoning/'
VERSION = '2026-12-18-v3'


def feature_rows(rules, telecom):
    rows = []
    for r in rules:
        if r['check'] not in ('snapshot_match', 'visual_source_check') or r['document_status'] != 'adopted':
            continue
        for n, t in enumerate(r.get('thresholds') or [{}]):
            rows.append(dict(feature_id=r['id'] + '-f' + str(n + 1), rule_id=r['id'], technology='data_center', state=r['state'], jurisdiction=r['jurisdiction'], jurisdiction_type=r['level'], geoid=r.get('map_geoid') or None, feature=t.get('metric') or r['topic'], value=t.get('value'), units=t.get('unit'), comparator=t.get('operator'), condition=t.get('context'), summary=r['summary'], section=r['locator'], effective=r.get('effective'), source_url=r['url'], source_sha256=r['sha256'], scope_class=r['scope_class'], scope_basis='research row scope; see ordinance-scope-audit.json'))
    for r in telecom['provisions']:
        if r['publication_status'] != 'published' or r['document_status'] != 'adopted' or r.get('framework_role') == 'project_condition':
            continue
        for n, t in enumerate(r.get('thresholds') or [r]):
            rows.append(dict(feature_id=r['id'] + '-f' + str(n + 1), rule_id=r['id'], technology='fiber_telecom', state=r['state'], jurisdiction=r['jurisdiction'], jurisdiction_type=r['jurisdiction_type'], geoid=r['geoid'], feature=t.get('feature') or r.get('feature') or r['title'], value=t.get('value', r.get('feature_value')), units=t.get('units', r.get('feature_units')), comparator=t.get('comparator', r.get('feature_comparator')), condition=t.get('condition') or r['summary'], summary=r['summary'], section=r['locator'], effective=r.get('effective'), source_url=r['url'], source_sha256=r['source_sha256'], scope_class=r['scope_class'], scope_basis=r['scope_basis'], framework_role=r.get('framework_role')))
    return rows


def ordinance_targets():
    t = json.loads((R / 'output/ordinance/summary.json').read_text())['targets']
    n, d = t['with_pathway_table'], t['denominator']
    return dict(numerator=n, denominator=d, percent=round(100 * n / d, 1), national_completeness=None, cutoff=t['cutoff'],
                measure='Target jurisdictions (80 percent of mapped facility markers per layer, plus the local follow-up queue) with a reviewed data-center zoning pathway table. Not ordinance completeness.',
                completed_or_explained=t['completed_or_explained'], status_counts=t['status_counts'])


def review_section():
    """Source changes awaiting review: both fetch dates and the passage diff around the quote."""
    queue = json.loads((R / 'output/ordinance/review_queue.json').read_text())
    if not queue:
        return '<h2>Source changes awaiting review</h2><p>None in this build. When a cited source changes, its rule is held and the passage diff appears here with both retrieval dates.</p>'
    items = ''.join('<li>' + html.escape(q['rule_id']) + ' (held; <a href="' + html.escape(q['url'], quote=True) + '">official source</a>): pinned copy retrieved ' + html.escape(str(q.get('pinned_fetched_at') or 'unknown')) + ', current copy ' + html.escape(str(q.get('fetched_at') or 'unknown')) + '; quote ' + ('not compared' if 'quote_in_current' not in q else 'still present' if q['quote_in_current'] else 'no longer found') + '<pre>' + html.escape('\n'.join(q.get('diff') or [q.get('note', '')])) + '</pre></li>' for q in queue)
    return '<h2>Source changes awaiting review</h2><ul>' + items + '</ul>'


def moratorium_page(rules):
    """Static timeline: one bar per measure from its verified start to its stated end (or the as-of date)."""
    from datetime import date
    reg = json.loads((R / 'output/ordinance/moratoria.json').read_text())
    as_of = date.fromisoformat(reg['as_of'])
    day = lambda v: date.fromisoformat(v) if re.fullmatch(r'\d{4}-\d{2}-\d{2}', v or '') else None
    dated = [(m, day(m['start']), day(m['end']) or (as_of if m['end'].startswith('open') else None)) for m in reg['measures']]
    span = [d for _, a, b in dated for d in (a, b) if d]
    lo, hi = min(span), max(span + [as_of])
    pct = lambda d: round(100 * (d - lo).days / max(1, (hi - lo).days), 1)
    rows = []
    for m, a, b in sorted(dated, key=lambda x: (x[1] or date.max, x[0]['jurisdiction'])):
        if a and b:
            bar = f'<span class="mbar" style="margin-left:{pct(a)}%;width:{max(1, pct(b) - pct(a))}%"></span>'
        else:
            bar = '<span class="mnote">start or end not verified</span>'
        scope = {True: 'data centers', 'broader': 'broader class', False: 'not data-center specific'}[m['dc_specific']]
        rows.append('<tr><td>' + html.escape(m['jurisdiction'] + ', ' + m['state']) + '</td><td>' + html.escape(m['start']) + '</td><td>' + html.escape(m['end']) + '</td><td>' + str(m['extensions']) + '</td><td>' + scope + '</td><td>' + html.escape(m['status']) + '</td><td class="mtrack">' + bar + '</td><td>' + (' '.join('<a href="' + html.escape(u, quote=True) + '">record</a>' for u in m.get('tracker_links', [])) or 'none') + '</td></tr>')
    recent = sorted((r for r in rules if r['check'] in ('snapshot_match', 'visual_source_check') and r['document_status'] == 'adopted' and (r.get('adopted') or r.get('effective'))), key=lambda r: max(r.get('adopted') or '', r.get('effective') or ''), reverse=True)[:40]
    changes = ''.join('<li>' + html.escape(max(r.get('adopted') or '', r.get('effective') or '')) + ' · ' + html.escape(r['jurisdiction'] + ', ' + r['state']) + ': <a href="records.html#' + html.escape(r['id'], quote=True) + '">' + html.escape(r.get('card_title') or r['topic']) + '</a></li>' for r in recent)
    style = '<style>.moratorium-table{max-width:100%;overflow-x:auto}.moratorium-table:focus-visible{outline:2px solid currentColor;outline-offset:2px}.mtrack{min-width:12rem}.mbar{display:block;height:.6rem;background:currentColor;opacity:.55;border-radius:2px}.mnote{font-size:.8rem}</style>'
    return (style + f'<p>As of {reg["as_of"]}. Start is the verified adoption date; end is the latest verified stated end, or "open as of" the register date. An action whose quote does not match its archived source is held and does not set a date. Timeline runs {lo} to {hi}. The <a href="https://pranava0x0.github.io/datacenterpolicytracker/#moratoriums">Data Center Policy Tracker</a> column links the companion tracker’s record for quick reference; it is a cross-reference, not the cited source.</p>'
            '<div class="moratorium-table" role="region" aria-label="Moratorium timeline" tabindex="0"><table><thead><tr><th>Jurisdiction</th><th>Start</th><th>End</th><th>Extensions</th><th>Covers</th><th>Status</th><th>Timeline</th><th>Policy tracker</th></tr></thead><tbody>' + ''.join(rows) + '</tbody></table></div>'
            + review_section() +
            '<h2>Most recently adopted or effective rules</h2><p>Published rules with a recorded adoption or effective date; most rules have neither (see ordinance-editions.csv).</p><ul>' + changes + '</ul>')


def page(title, description, body, path):
    url = BASE + path
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)}</title><meta name="description" content="{html.escape(description, quote=True)}"><link rel="canonical" href="{url}"><meta property="og:title" content="{html.escape(title, quote=True)}"><meta property="og:description" content="{html.escape(description, quote=True)}"><meta property="og:url" content="{url}"><meta property="og:type" content="website"><link rel="stylesheet" href="style.css"></head><body><header><h1>{html.escape(title)}</h1></header><main class="info-page"><nav><a href="index.html">Atlas</a> · <a href="downloads.html">Downloads</a> · <a href="about.html">Methods and limits</a> · <a href="accuracy.html">Accuracy audit</a> · <a href="explorer.html">Compare features</a> · <a href="records.html">Ordinance index</a> · <a href="moratoria.html">Moratoria</a></nav>{body}</main></body></html>'''


def accuracy_body(audit):
    metric_names = {'discovery': 'Controlling-document discovery (jurisdictions)',
                    'fields': 'Field agreement (explicit comparisons)',
                    'currency': 'Edition and currency agreement (explicit comparisons)'}
    def cells(metrics):
        out = []
        for key, name in metric_names.items():
            m = metrics[key]
            value = 'Not measured' if m['percent'] is None else str(m['percent']) + '%'
            interval = '—' if m['wilson_95'] is None else ' to '.join(map(str, m['wilson_95'])) + '%'
            out.append('<tr><th scope="row">' + name + '</th><td>' + str(m['numerator']) + '/' + str(m['denominator']) + '</td><td>' + value + '</td><td>' + interval + '</td></tr>')
        return ''.join(out)
    outcomes = ', '.join(html.escape(k.replace('_', ' ')) + ': ' + str(v) for k, v in sorted(audit['outcomes'].items()))
    strata = ''.join('<tr><th scope="row">' + html.escape(s['stratum']) + '</th><td>' + str(s['sampled']) + '/' + str(s['population']) + '</td><td>' + str(s['metrics']['discovery']['numerator']) + '/' + str(s['metrics']['discovery']['denominator']) + '</td><td>' + str(s['metrics']['fields']['numerator']) + '/' + str(s['metrics']['fields']['denominator']) + '</td><td>' + str(s['metrics']['currency']['numerator']) + '/' + str(s['metrics']['currency']['denominator']) + '</td></tr>' for s in audit['strata'])
    return ('<style>.audit-table{max-width:100%;overflow-x:auto;margin:1rem 0}.info-page p{margin:.8rem 0}.info-page h2{margin-top:1.2rem}.audit-table table{border-collapse:collapse;width:100%}.audit-table th,.audit-table td{padding:.5rem;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}.audit-table caption{text-align:left;margin-bottom:.5rem}</style><p>National accuracy and completeness are unknown. Source hashes and automated passage checks establish reproducibility; they do not measure interpretation or discovery accuracy.</p>'
            '<h2>Independent review progress</h2><p>Frozen draw: ' + html.escape(audit['draw_id']) + '. ' + str(audit['sample_size']) + ' entries; ' + outcomes + '. Recorded review time: ' + str(audit['review_minutes']) + ' minutes.</p>'
            '<p>The worksheet requires a documented independent search before comparison with the atlas. Pending and blocked entries do not enter score denominators. No-document searches are recorded separately and do not establish absence of a rule.</p>'
            '<div class="audit-table" role="region" aria-label="Sample agreement table" tabindex="0"><table><caption>Agreement in the reviewed sample</caption><thead><tr><th>Measure and unit</th><th>Agreements / comparisons</th><th>Result</th><th>Descriptive 95% Wilson interval</th></tr></thead><tbody>' + cells(audit['metrics']) + '</tbody></table></div>'
            '<p>' + html.escape(audit['limits']) + '</p>'
            '<h2>Sample design</h2><p>' + str(audit['sample_size']) + ' entries across government type, facility-marker band and existing discovery status. The geographic panel contains active counties, municipalities and townships. Special-district and tribal-government rosters are supplementary panels; their authority is not assumed. Unmapped facility markers mean unknown. Equal allocation across strata deliberately includes apparent negatives and unavailable sites. Rosters and geographic entries can overlap.</p>'
            '<div class="audit-table" role="region" aria-label="Audit strata table" tabindex="0"><table><caption>Strata and score denominators</caption><thead><tr><th>Type | marker band | discovery status</th><th>Draw / frame entries</th><th>Discovery agreement</th><th>Field agreement</th><th>Currency agreement</th></tr></thead><tbody>' + strata + '</tbody></table></div>'
            '<p>Download the <a href="downloads/audit-draw.json">frozen draw and input hashes</a>, <a href="downloads/audit-labels.json">search worksheet</a>, <a href="downloads/audit-adjudications.json">adjudication log</a> and <a href="downloads/audit-scores.json">score report</a>. Blank labels are unfinished work.</p>')


def build():
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    downloads = SITE / 'downloads'
    downloads.mkdir()
    rules = json.loads((R / 'output/rules.json').read_text())
    telecom = json.loads((R / 'output/telecom/release.json').read_text())
    audit_folder = R / 'data/audit/2026-12-18'
    audit = write_report(audit_folder, R / 'output/audit/2026-12-18.json')
    features = feature_rows(rules, telecom)
    research = research_status()
    compass_interchange()
    csv_write(downloads / 'features.csv', features)
    (downloads / 'features.json').write_text(json.dumps(features, ensure_ascii=False, indent=2) + '\n')
    copied = {'data-center-rules.csv': 'output/published.csv', 'data-center-research.json': 'output/rules.json', 'data-center-history.csv': 'output/permit_history.csv', 'data-center-geographies.geojson': 'output/jurisdictions.geojson', 'data-center-held.csv': 'output/holds.csv', 'priority-localities.csv': 'output/priority_localities.csv', 'priority-backlog.csv': 'output/priority_local_backlog.csv', 'telecom-release.json': 'output/telecom/release.json'}
    copied.update({'telecom-' + n + '.csv': 'output/telecom/' + n + '.csv' for n in ('provisions', 'published', 'held', 'instruments', 'events', 'locations', 'coverage', 'authority_coverage', 'row_control')})
    copied.update({'ordinance-' + n.replace('_', '-'): 'output/ordinance/' + n for n in ('editions.csv', 'target_coverage.csv', 'moratoria.csv', 'moratorium_actions.csv')})
    copied.update({'audit-' + name: 'data/audit/2026-12-18/' + name for name in ('draw.json', 'labels.json', 'adjudications.json')})
    copied.update({'national-research-status.json': 'output/research/national-status.json', 'research-priority-targets.csv': 'output/research/priority-targets.csv', 'compass-data-center-interchange.json': 'output/compass/data-center-interchange.json', 'compass-metric-crosswalk.json': 'output/compass/metric-crosswalk.json'})
    copied.update({'telecom-scope.csv': 'output/telecom/state_scope.csv', 'telecom-scope.json': 'output/telecom/state_scope.json'})
    copied.update({'compass-data-center-schema.json': 'data/compass_contract/data_centers_schema.json', 'compass-contract-manifest.json': 'data/compass_contract/manifest.json', 'compass-plugin-config.yaml': 'data/compass_contract/plugin_config.yaml', 'compass-plugin-entrypoint.py': 'data/compass_contract/__init__.py', 'compass-upstream-LICENSE.txt': 'data/compass_contract/LICENSE'})
    copied['compass-author-excerpt-reviews.json'] = 'data/compass_contract/excerpt_reviews.json'
    smoke = R / 'output/research/compass-upstream-smoke.json'
    if smoke.exists():
        report = json.loads(smoke.read_text())
        if report['input_sha256'] != hashlib.sha256((R/'output/compass/data-center-interchange.json').read_bytes()).hexdigest():
            raise ValueError('Upstream finalizer report is stale; repeat scripts/review/compass_upstream_smoke.py for this candidate export')
        candidates = R / 'output/compass/upstream-finalized-candidates.csv'
        if not report['passed'] or report['output_sha256'] != hashlib.sha256(candidates.read_bytes()).hexdigest():
            raise ValueError('Upstream finalizer candidate CSV does not match its passing report')
        copied['compass-upstream-finalizer-report.json'] = 'output/research/compass-upstream-smoke.json'
        copied['compass-upstream-candidates.csv'] = 'output/compass/upstream-finalized-candidates.csv'
    copied['audit-scores.json'] = 'output/audit/2026-12-18.json'
    copied['ordinance-scope-audit.json'] = 'output/scope_audit.json'
    for name, source in copied.items():
        shutil.copyfile(R / source, downloads / name)
    contract_manifest = json.loads((R / 'data/compass_contract/manifest.json').read_text())
    names = {'data_centers_schema.json': 'compass-data-center-schema.json', 'plugin_config.yaml': 'compass-plugin-config.yaml', '__init__.py': 'compass-plugin-entrypoint.py', 'LICENSE': 'compass-upstream-LICENSE.txt'}
    for item in contract_manifest['files']:
        item['download_name'] = names[item['path']]
    (downloads / 'compass-contract-manifest.json').write_text(json.dumps(contract_manifest, indent=2) + '\n')
    with (R / 'output/priority_localities.csv').open() as f:
        priority = [r for r in csv.DictReader(f) if r['group'] != 'statistical place']
    matched = sum(int(r['reviewed_local_register_rows']) > 0 for r in priority)
    coverage = dict(data_center=dict(national_completeness=None, measure='Priority locality entries with a matched reviewed local-register action; not ordinance completeness or distinct governments', numerator=matched, denominator=len(priority), percent=round(100 * matched / len(priority), 1)), fiber_telecom=telecom['coverage_summary']['pilot'], fiber_telecom_virginia=telecom['coverage_summary']['virginia'],
                    fiber_telecom_virginia_street_authorities=telecom['coverage_summary']['street_authorities'],
                    data_center_ordinance_targets=ordinance_targets())
    (downloads / 'coverage.json').write_text(json.dumps(coverage, indent=2) + '\n')
    schema = dict(source_capture='capture_method says how the pinned source bytes were obtained: "HTTP response" for an automated fetch, "manual: <method>" for a page a person saved because the publisher refuses automated retrieval. A manual capture shows what the page said when saved, not that it is the edition in force.', date_fields='Telecom original_target, revised_target and completion_date are agency tracker fields and do not establish physical construction timing. Event date and date_role travel together. Current validity is unconfirmed independently of reported application approval.', coverage_interpretation='Numerators count authorities with a source check marked verified; partial reviews are excluded. A verified check can concern guidance or a filed proposal. Adoption, publication and history completeness are separate.', schema_version='1.2.0', release=VERSION, data_center_history_as_of='2026-11-15', telecom_as_of=telecom['as_of'], csv_safety='Formula-like CSV cells beginning with =, +, -, @, tab or CR receive an apostrophe prefix. JSON preserves original values; do not strip arbitrary source apostrophes.', nulls='Empty CSV cell and JSON null mean unknown or inapplicable; never a negative finding.', history_classification='Data-center review_class is a workflow class, not approval status; land-use cases can be pending, denied or withdrawn. Count rows as records/actions, not distinct permits.', telecom_coverage_baseline=telecom['coverage_summary'], telecom_road_maintenance=telecom['coverage_summary']['road_maintenance'], project_linkage='project_id is null when no official cross-instrument project identity is established. Applicant name or proximity is insufficient.', identifiers='All GEOIDs and identifiers are strings. Preserve leading zeros. geoid describes issuing geography for features, work location for instrument-location rows.', units='Feature value, comparator, units and condition must travel together. Each quantitative threshold has its own linked feature row. Qualitative features have null value/units.', technologies=['data_center', 'fiber_telecom'], table_units=dict(features='One adopted, published legal feature; excludes guidance, held research, individual approvals and history.', rules='One reviewed requirement, with document_status and telecom publication_status; thresholds can contain several features. Full research includes holds; telecom-published excludes them.', instruments='One documented application, permit or easement authorization. Count only land_use_permit as a permit; validity is separate.', events='One dated action, linked by instrument_id. Repeated identical VDOT steps are deduplicated; different starts remain separate.', locations='One agency-reported instrument location, linked by instrument_id; geometry null when route unmapped.', coverage='One researched authority/locality source check with explicit limits.', authority_coverage='One government or VDOT entry in the pinned 2022 Virginia baseline; source review is not ROW ownership or a permit census.'), relationships=['features.rule_id -> data-center-research.id or telecom-provisions.id', 'telecom-events.instrument_id -> telecom-instruments.id', 'telecom-locations.instrument_id -> telecom-instruments.id'], compass='features.csv uses the atlas extension schema and is not an official NLR release. The separate numeric candidate subset uses a reviewed crosswalk and has a recorded upstream finalizer test; independent legal review and hosted viewer ingestion remain pending.', field_dictionary={k: v for k, v in [('feature_id','Stable feature key; original rule ID plus ordinal. Ordinals are release-scoped.'),('rule_id','Stable reviewed source requirement ID.'),('scope_class','data_center_specific, high_energy_facility (data-center features), large_load_specific (telecom) or general. Specific labels are checked against the source text: ordinance-scope-audit.json and the telecom scope_check field.'),('framework_role','Telecom only: state_framework, state_agency_rule, state_executive_directive, state_agency_guidance, state_tax_incentive, local_rule, local_guidance or project_condition. State law that limits local authority is kept apart from the local rule it bounds.'),('scope_basis','Evidence and limits of telecom customer/provider scope.'),('technology','data_center or fiber_telecom.'),('state','Two-letter US postal code.'),('jurisdiction','Named authority jurisdiction; not work location.'),('jurisdiction_type','State, county, municipality or other original authority type.'),('geoid','String identifier or null. Never coerce to number.'),('feature','Measurement metric or qualitative requirement.'),('value','Number, source-supported nonnumeric value, or null; preserve type from JSON.'),('units','Source-reviewed unit; not inferred from prose.'),('comparator','Original comparison such as >=, > or <=; null for qualitative features.'),('condition','Scope, exceptions and alternatives.'),('summary','Reviewed legal summary; not parcel advice.'),('section','Original legal locator.'),('effective','Supported ISO date or null; never retrieval date.'),('source_url','Primary official source URL.'),('source_sha256','SHA-256 of archived source bytes.')]})
    schema['compass_interchange'] = dict(contract_tag='v0.34.0', payload_schema='compass-data-center-schema.json', dataset='compass-data-center-interchange.json',
                                       author_excerpts='compass-author-excerpt-reviews.json',
                                       upstream_finalizer_report='compass-upstream-finalizer-report.json' if smoke.exists() else None,
                                       upstream_candidates='compass-upstream-candidates.csv' if smoke.exists() else None,
                                       scope='Candidate numeric subset only. The separate report tests the actual upstream structured-data finalizer; it does not validate independent legal interpretation, LLM extraction or hosted viewer ingestion.')
    schema['telecom_as_of_meaning'] = 'Baseline snapshot date. Later additions carry individual source-capture dates; telecom-scope.json.as_of records the matrix revision. No uniform current-law review is implied.'
    schema['independent_audit'] = dict(draw='audit-draw.json: frozen sample, input hashes and stratum frame/draw counts', labels='audit-labels.json: one worksheet entry per sampled ID, joined by sample_id to draw.sample.id', adjudications='audit-adjudications.json: decisions linked by label.adjudication to adjudication.id', scores='audit-scores.json: validated sample agreement; null percentage when denominator is zero; not national accuracy')
    (downloads / 'schema.json').write_text(json.dumps(schema, indent=2) + '\n')
    manifest = dict(release=VERSION, schema_version='1.2.0', coverage=coverage, files=[])
    for p in sorted(downloads.iterdir()):
        item = dict(name=p.name, bytes=p.stat().st_size, sha256=hashlib.sha256(p.read_bytes()).hexdigest())
        if p.suffix == '.csv':
            with p.open() as f:
                item['rows'] = sum(1 for _ in csv.DictReader(f))
        manifest['files'].append(item)
    (downloads / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    with zipfile.ZipFile(downloads / ('atlas-' + VERSION + '.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for p in sorted(downloads.iterdir()):
            if p.suffix != '.zip':
                info=zipfile.ZipInfo(p.name,date_time=(2026,12,18,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(info,p.read_bytes())
    archive=downloads / ('atlas-' + VERSION + '.zip')
    (downloads / 'archive.sha256').write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name+'\n')
    for p in (R / 'viewer').iterdir():
        if p.suffix == '.html':
            public_html = re.sub(r'href="\.\./docs/[^"]+"', 'href="about.html"', p.read_text())
            (SITE / p.name).write_text(public_html)
        elif p.suffix == '.css':
            shutil.copyfile(p, SITE / p.name)
    # All viewer entry points are self-contained or redirect to index. The directory uses these local files.
    for name in ['coverage.js', 'coverage-data.js']:
        if (R / 'viewer' / name).exists():
            shutil.copyfile(R / 'viewer' / name, SITE / name)
    index = (SITE / 'index.html').read_text()
    description = 'Search cited data-center zoning rules and permit history. Explore a separate Virginia fiber and telecom right-of-way pilot, download datasets, and print the map.'
    metadata = f'<meta name="description" content="{description}"><link rel="canonical" href="{BASE}"><meta property="og:title" content="Data center zoning and telecom rights-of-way"><meta property="og:description" content="{description}"><meta property="og:url" content="{BASE}"><meta property="og:type" content="website"><meta name="twitter:card" content="summary">'
    structured = dict({'@context':'https://schema.org','@type':'Dataset','name':'Data center zoning and Virginia telecom ROW atlas','description':description,'url':BASE,'dateModified':'2026-12-18','isAccessibleForFree':True,'distribution':[{'@type':'DataDownload','encodingFormat':'text/csv','contentUrl':BASE+'downloads/features.csv'},{'@type':'DataDownload','encodingFormat':'application/json','contentUrl':BASE+'downloads/telecom-release.json'}]})
    index = index.replace('</head>', metadata + '<script type="application/ld+json">' + json.dumps(structured) + '</script></head>')
    # Local development links into ../docs are replaced with actual public destinations.
    index = re.sub(r'href="\.\./docs/[^"]+"', 'href="about.html"', index)
    # The moratorium timeline is a generated static page, so the link is added to the published index only.
    index = index.replace('<a href="coverage.html">Jurisdiction directory</a>', '<a href="coverage.html">Jurisdiction directory</a><a href="moratoria.html">Moratoria</a>', 1)
    index = index.replace('<noscript>', '<noscript><p>Browse the <a href="records.html">ordinance index</a> or <a href="downloads.html">download the datasets</a> without JavaScript.</p>')
    (SITE / 'index.html').write_text(index)
    dc, tc, va = coverage['data_center'], coverage['fiber_telecom'], coverage['fiber_telecom_virginia']
    coverage_body = f'<h2>Coverage and incompleteness</h2><p>Data centers: {dc["percent"]}% ({dc["numerator"]}/{dc["denominator"]}) of priority locality entries have a matched action in a reviewed local register. This measures evidence coverage, not the share of ordinances collected. National ordinance completeness is unknown.</p><p>Fiber and telecom: {tc["percent"]}% ({tc["numerator"]}/{tc["denominator"]}) of the original Virginia pilot authorities have an archived primary-source review. Statewide source checks: {va["percent"]}% ({va["numerator"]}/{va["denominator"]}) against a pinned 2022 Census baseline of 322 general-purpose governments plus VDOT. This is not a current government census, code completeness or road ownership inventory. Leesburg has a partial charter review; its ROW permit process remains blocked. Histories are bounded samples; national and history completeness are unknown. Ohio and Texas checks do not count toward Virginia. Only checks marked verified count; partial reviews do not. A verified source check can cover guidance or a filed proposal and does not establish adoption.</p>'
    links = ''.join(f'<li><a href="downloads/{html.escape(p.name)}" download>{html.escape(p.name)}</a> ({p.stat().st_size:,} bytes)</li>' for p in sorted(downloads.iterdir()))
    body = '<p>Version ' + VERSION + '. Data-center history through November 15, 2026. Telecom baseline snapshot: November 21, 2026, with later additions carrying individual source-capture dates. Source currency varies; the matrix revision is recorded in telecom-scope.json. The filtered CSV button in the atlas exports the current list.</p>' + coverage_body + '<h2>Download</h2><ul>' + links + '</ul><h2>What is a row?</h2><p>A feature is one legal requirement or measurement. A history row is an action, not necessarily a permit. Telecom applications, instruments, events and locations have separate tables and stable links. Read schema.json before joining them. Keep GEOIDs as strings.</p><p>The ZIP contains the same tables, schema and SHA-256 manifest. <a href="https://github.com/pranava0x0/data-center-zoning/releases">Version archives on GitHub Releases</a> preserve earlier datasets across site updates. The full telecom provisions table and research JSON include held records. telecom-published.csv excludes holds; telecom-held.csv lists filed proffers and historical law pending currency review. Guidance is included in the published requirement table but excluded from adopted features. telecom-authority_coverage.csv lists the Virginia follow-up queue. Each authority source check establishes only the cited document, not a complete local code or permit history.</p>'
    (SITE / 'downloads.html').write_text(page('Download the zoning and ROW datasets', 'Versioned CSV, JSON, GeoJSON and ZIP downloads with schemas, checksums and separate coverage measures.', body, 'downloads.html'))
    about = '<h2>What does the atlas cover?</h2><p>The data-center collection and the Virginia wireline fiber/telecom pilot are separate research areas. Telecom requirements distinguish data center connectivity from general provider/work classes. Some tax provisions concern network equipment without naming fiber. Instruments are linked to a data center only when an official record establishes that relationship; none of the current instruments establishes one. Filed proffers and unchecked historical statutes are held separately.</p>' + coverage_body + '<h2>How reliable are the records?</h2><p>Published requirements pass archived-source integrity, passage, review-pin, geography and taxonomy checks. Numeric extraction recipes are replayed independently. These tests do not establish repeal status, complete discovery, current enforcement or parcel eligibility. Some agency roles are inferred and labeled in the export; a publisher is not automatically a decision-maker. Read the primary instrument before relying on a rule.</p><h2>What do map counts mean?</h2><p>Data-center maps distinguish provisions and distinct permits by reported status. Telecom maps count requirements, instruments/applications and dated actions separately. County and city totals may overlap; never add them to infer unique instruments. There are no inferred fiber routes. A blank place means no matching atlas record.</p><h2>How do I save the map as PDF?</h2><p>Select the technology, place and map metric, then choose Print map / PDF. In the browser print dialog, select Save as PDF. The map, selected scope, metric and coverage note are retained. No external map service is needed.</p><h2>Can I import this into COMPASS?</h2><p>The feature table is a versioned atlas extension inspired by the NLR feature model. It is not a certified COMPASS release, and direct NLR ingestion has not been tested. Fairfax building and equipment setbacks export as two linked feature rows. A permit and its timeline live in separate history tables.</p><h2>Sources, corrections and reuse</h2><p>Official source links, section locators, snapshot hashes and dates travel with the records. Source captures distinguish raw agency bytes from extracted primary-publisher text. Source materials retain their original rights; no blanket license is asserted for third-party documents. Submit corrections with the record ID and official source.</p><p><a href="https://github.com/pranava0x0/data-center-zoning/issues">Report a correction</a> · <a href="https://github.com/pranava0x0/data-center-zoning">Source code and audit documents</a></p>'
    accuracy = accuracy_body(audit)
    accuracy_html = page('Accuracy and independent review', 'Frozen audit sample, independent review progress and separate discovery, field and currency scores.', accuracy, 'accuracy.html')
    (SITE / 'accuracy.html').write_text(accuracy_html)
    explorer = render_explorer(features, research)
    (SITE / 'explorer.html').write_text(explorer)
    (R / 'viewer/explorer.html').write_text(explorer)
    local_accuracy = accuracy_html
    for name in ('draw', 'labels', 'adjudications'):
        local_accuracy = local_accuracy.replace('downloads/audit-' + name + '.json', '../data/audit/2026-12-18/' + name + '.json')
    local_accuracy = local_accuracy.replace('downloads/audit-scores.json', '../output/audit/2026-12-18.json')
    (R / 'viewer/accuracy.html').write_text(local_accuracy)
    about += '<p><a href="accuracy.html">Independent accuracy audit and review progress</a></p>'
    (SITE / 'about.html').write_text(page('Methods, coverage and limits', 'How the atlas separates ordinances, requirements, permit actions and two technology collections.', about, 'about.html'))
    articles = []
    for r in rules:
        if r['check'] not in ('snapshot_match', 'visual_source_check'):
            continue
        articles.append('<article id="' + html.escape(r['id'], quote=True) + '"><h2>' + html.escape(r.get('card_title') or r['topic']) + '</h2><p>' + html.escape(r['jurisdiction'] + ', ' + r['state'] + ' · ' + r['document_status']) + '</p><p>' + html.escape(r['summary']) + '</p><p><a href="' + html.escape(r['url'], quote=True) + '">Official source</a> · ' + html.escape(r['locator']) + '</p></article>')
    (SITE / 'records.html').write_text(page('Data-center ordinance index', 'Cited summaries of data-center ordinances and permitting requirements, readable without JavaScript.', '<p>Data-center records only. Agency guidance and individual decisions are labeled. <a href="index.html#view=telecom">Fiber and telecom ROW records</a> have a separate collection.</p>' + ''.join(articles), 'records.html'))
    (SITE / 'moratoria.html').write_text(page('Data center moratoria and recent changes', 'Dated register of data center moratoria with extensions and end dates, and rules adopted or effective most recently.', moratorium_page(rules), 'moratoria.html'))
    def telecom_article(r):
        label = ' · '.join([r['jurisdiction'] + ', ' + r['state'], r['record_type'], r['document_status'], r['publication_status'], r['scope_class']])
        return '<article id="'+html.escape(r['id'],quote=True)+'"><h2>'+html.escape(r['title'])+'</h2><p>'+html.escape(label)+'</p><p>'+html.escape(r['summary'])+'</p><p>'+html.escape(r['scope_basis'])+'</p><p>'+html.escape(r['locator'])+' · <a href="'+html.escape(r['url'],quote=True)+'">Official source</a></p></article>'
    current=[r for r in telecom['provisions'] if r['publication_status']=='published']
    held=[r for r in telecom['provisions'] if r['publication_status']=='held']
    telecom_articles='<h2>Published requirements ('+str(len(current))+')</h2>'+''.join(map(telecom_article,current))+'<h2>Held research ('+str(len(held))+')</h2><p>These records are not established as current adopted requirements. Filed proffers need adoption evidence. They are excluded from the current interactive view and adopted-feature export.</p>'+''.join(map(telecom_article,held))
    (SITE/'telecom.html').write_text(page('Fiber and telecom ROW requirements','Cited fiber and telecom ROW requirements for all 50 states and DC, with Virginia local detail, data-center fiber provisions, published guidance and clearly held proposals or historical law.',coverage_body+telecom_articles,'telecom.html'))
    (SITE / 'llms.txt').write_text(f'''# Data center zoning and telecom ROW atlas

> Source-linked research, not parcel eligibility or legal advice. National completeness is unknown.

- [Atlas]({BASE}): Data-center rules and history; separate Virginia fiber/telecom ROW view.
- [Static telecom requirements]({BASE}telecom.html): Published requirements and separately held research; Virginia expansion with limited Ohio and Texas records.
- [Static ordinance index]({BASE}records.html): Cited data-center summaries without JavaScript.
- [Methods and limits]({BASE}about.html): Units, dates, authority and incompleteness.
- [Downloads]({BASE}downloads.html): CSV, JSON, GeoJSON and ZIP.
- [Version archives](https://github.com/pranava0x0/data-center-zoning/releases): Preserved dataset ZIPs and checksums.
- [Schema]({BASE}downloads/schema.json): Versioned table definitions and relationships.
- [Manifest]({BASE}downloads/manifest.json): Release, row counts and SHA-256 hashes.
- [Coverage]({BASE}downloads/coverage.json): Numerators, denominators and definitions.

## Interpretation
Data centers and fiber/telecom are distinct technologies. Telecom source checks distinguish the original four-authority Virginia pilot from a 323-entry 2022 Virginia government/VDOT baseline. Neither measures ordinance or history completeness. Numerators count verified source-review milestones, which can cover guidance or filed proposals; partial checks are excluded and adoption is tracked separately. Leesburg permit-process access is blocked; charter review is partial. Ohio and Texas checks are excluded from Virginia percentages. Data center connectivity and general provider requirements have explicit scope fields. Filed proffers and unchecked historical laws are held, not current adopted requirements. A project locality is not the permitting authority. Agency guidance is not an enacted ordinance. Applications, hearings, conveyance votes and timeline actions are not interchangeable with issued permits. Approved does not establish current validity. Do not infer a data-center customer, route geometry or zero-rule finding. Preserve source URL, section, scope, exceptions, comparator and units. Use source dates, not retrieval dates, for legal effect. Read primary sources and report holds or unresolved roles.
''')
    (SITE / 'robots.txt').write_text('User-agent: *\nAllow: /\nSitemap: ' + BASE + 'sitemap.xml\n')
    (SITE / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + ''.join('<url><loc>' + BASE + p + '</loc></url>' for p in ['', 'downloads.html', 'about.html', 'records.html', 'telecom.html', 'coverage.html', 'moratoria.html', 'accuracy.html', 'explorer.html']) + '</urlset>')
    (SITE / '.nojekyll').touch()
    (SITE / '404.html').write_text(page('Page not found', 'Return to the zoning atlas.', '<p><a href="' + BASE + '">Open the atlas</a></p>', '404.html'))
    print(f'Pages artifact: {len(features)} features; {len(manifest["files"])} checksummed downloads; {sum(p.stat().st_size for p in SITE.rglob("*") if p.is_file()):,} bytes')


if __name__ == '__main__':
    build()
