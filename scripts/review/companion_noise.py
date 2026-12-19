"""Reproduce companion noise-engine integration findings without changing its workspace.

python3 scripts/review/companion_noise.py --repo '/path/to/data center digital twin'
An exit code of 1 means an integration check failed, not that the atlas build failed.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    args = parser.parse_args()
    root = args.repo.resolve()
    sys.path.insert(0, str(root/'tools'))
    spec = importlib.util.spec_from_file_location('companion_screen_proposal', root/'tools/screen_proposal.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cfg = dict(it_mw=10, cooling='chiller', mode='grid', home_dist_m=150)
    result = module.screen_proposal(cfg, dict(day_dba=45, night_dba=55))
    script = """
const iso=require(process.argv[1]);const r=JSON.parse(process.argv[2]);
const p={ds:[0,25],dba:{W:[80,70],E:[80,70],N:[80,70],S:[80,70]},dbc:{W:[85,75],E:[85,75],N:[85,75],S:[85,75]}};
const receiver={dba:r.dba,dbc:r.dbc,ca_gap:r.ca_gap,dist_m:150,equip_dist_m:150};
const day=iso.evaluateOrdinance(p,[receiver],{day_dba:45,night_dba:55,mode:'grid'});
const empty=iso.evaluateOrdinance(p,[],{day_dba:60,night_dba:50});
const setback=iso.evaluateOrdinance(p,[receiver],{day_dba:100,night_dba:100,setback_m:305,measurement_point:'property_line'});
console.log(JSON.stringify({day_pass:day.pass,empty_pass:empty.pass,setback_pass:setback.pass}));
"""
    js = json.loads(subprocess.check_output(['node','-e',script,str(root/'viz/iso9613.js'),json.dumps(result)]))
    py_setback = module.screen_proposal(cfg, dict(day_dba=100,night_dba=100,setback_m=305,measurement_point='property_line'))
    checks = dict(daytime_verdict_parity=result['pass_ordinance']==js['day_pass'],
                  no_positive_verdict_without_receivers=js['empty_pass'] is not True,
                  zoning_setback_verdict_parity=py_setback['pass_ordinance']==js['setback_pass'])
    report = dict(repository=str(root), revision=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD']).decode().strip(),
                  working_tree_dirty=bool(subprocess.check_output(['git','-C',str(root),'status','--porcelain'])),
                  engine_sha256={name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in ['tools/screen_proposal.py','viz/iso9613.js']},
                  custom_test_limits='Hypothetical inputs only; not a test of any actual ordinance.',
                  python_day_pass=result['pass_ordinance'], python_setback_pass=py_setback['pass_ordinance'],
                  javascript=js, checks=checks, integration_ready=all(checks.values()),
                  readiness_scope='Three modeled numeric-engine regression checks only; not legal ingestion or acoustic accuracy validation.',
                  adopted_legal_presets_validated=False)
    print(json.dumps(report,indent=2))
    return 0 if report['integration_ready'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
