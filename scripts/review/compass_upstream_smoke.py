"""Run the installed COMPASS 0.34.0 data-center finalizer on atlas candidates, offline.

Requires Python >=3.12 and an unmodified INFRA-COMPASS==0.34.0 installation.
This tests the actual upstream structured-data finalizer, not LLM extraction or hosted viewer import.
"""
import argparse
from collections import Counter
import csv
import hashlib
from importlib.metadata import version
from importlib.resources import files
import json
from pathlib import Path
import re
import socket

R = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='Separate scratch directory; candidates are not a publication-ready legal database')
    args = parser.parse_args()
    if version('INFRA-COMPASS') != '0.34.0':
        raise ValueError('Install the exact upstream 0.34.0 release')
    def blocked(*args, **kwargs):
        raise RuntimeError('Networking disabled during COMPASS finalizer smoke test')
    from compass.extraction.data_centers import COMPASSDataCentersExtractor
    from compass.utilities.jurisdictions import Jurisdiction
    import pandas as pd
    # Upstream imports bootstrap NLTK corpora. Network blocking begins before candidate data is processed.
    contract = json.loads((R/'data/compass_contract/manifest.json').read_text())
    module_root = files('compass.extraction.data_centers')
    for item in contract['files']:
        if item['path'] == 'LICENSE':
            continue
        if hashlib.sha256((module_root/item['path']).read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('Installed upstream contract differs from the pinned release: ' + item['path'])
    socket.socket.connect = socket.socket.connect_ex = socket.create_connection = socket.getaddrinfo = blocked

    args.out.mkdir(parents=True, exist_ok=True)
    payload_path = R / 'output/compass/data-center-interchange.json'
    data = json.loads(payload_path.read_text())
    names = {r['state']:r['name'] for r in csv.DictReader((R/'data/national/priority.csv').open())}
    expected = []
    expected_excerpts = []
    doc_infos = []
    for index, bundle in enumerate(data['bundles']):
        jur = bundle['jurisdiction']
        # County-qualified township labels are explicit in the atlas; retain the county separately.
        if jur['level'] == 'county':
            county, subdivision = re.sub(r' County$', '', jur['name']), None
        elif jur['level'] == 'township':
            match = re.fullmatch(r'(.+) Township \((.+) County\)', jur['name'])
            if not match:
                raise ValueError('An explicit township/county crosswalk is required: ' + jur['name'])
            subdivision, county = match.groups()
        else:
            county, subdivision = None, jur['name']
        jurisdiction = Jurisdiction(jur['level'], names[jur['state']], county=county,
                                    subdivision_name=subdivision, code=jur['geoid'])
        rows = []
        for row, sidecar in zip(bundle['payload']['outputs'],bundle['sidecars']):
            record = dict(row, quantitative=True, source=sidecar['source_url'])
            rows.append(record)
            expected.append((jur['geoid'],row['feature'],row['data_center_type'] or '',str(float(row['value'])),row['units'],sidecar['source_url']))
            expected_excerpts.append(row['ordinance_text'])
        source_csv = args.out / f'jurisdiction-{index:02d}.csv'
        pd.DataFrame(rows).to_csv(source_csv,index=False)
        doc_infos.append(dict(ord_db_fp=source_csv,jurisdiction=jurisdiction))
    # The unmodified official plugin executes its own normalization, post-processing, and CSV writer.
    count = COMPASSDataCentersExtractor.save_structured_data(doc_infos,args.out)
    output = args.out / 'ordinances.csv'
    with output.open(encoding='utf-8-sig',newline='') as stream:
        rows = list(csv.DictReader(stream))
    actual = [(r['FIPS'],r['feature'],r['data_center_type'],str(float(r['value'])),r['units'],r['source']) for r in rows]
    checks = dict(all_candidate_values_and_sources_preserved=Counter(actual)==Counter(expected),
                  exact_row_count=len(rows)==data['exported_outputs'],
                  contributing_bundles=count==len(data['bundles']),
                  full_excerpts_preserved=Counter(r['ordinance_text'] for r in rows)==Counter(expected_excerpts))
    report = dict(upstream_version=version('INFRA-COMPASS'),
                  upstream_tag='v0.34.0', upstream_commit='28d015c64b5cdcb616a4cd8fcf6fa5433299a08a',
                  operation='COMPASSDataCentersExtractor.save_structured_data (unmodified installed upstream plugin)',
                  networking_disabled_during_finalizer=True, import_bootstrap_may_download_nltk_corpora=True,
                  installed_contract_hashes_match=True, extraction_executed=False, hosted_viewer_ingestion_tested=False,
                  input_sha256=hashlib.sha256(payload_path.read_bytes()).hexdigest(),
                  output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                  output_rows=len(rows), contributing_bundles=count, checks=checks, passed=all(checks.values()),
                  legal_review='Candidates only. Author excerpt review is recorded separately; independent semantic/adoption review remains pending.')
    (args.out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
