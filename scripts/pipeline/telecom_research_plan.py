"""Split open cells of the per-state telecom matrix into research batches, one work order per batch.

    python3 scripts/pipeline/telecom_research_plan.py --out DIR                       # every open core cell, 4 batches
    python3 scripts/pipeline/telecom_research_plan.py --out DIR --dimension small_wireless --batches 3
    python3 scripts/pipeline/telecom_research_plan.py --out DIR --status blocked      # retry blocked cells

Writes DIR/batch-N.md (a self-contained brief for one research agent or person) and DIR/plan.json (the cells in each
batch, for scripts/pipeline/telecom_batch_review.py). Offline: reads only committed data. The agent writes findings to
DIR/batch-N.json, dry-runs them with scripts/collectors/telecom_intake.py, and never applies them; a reviewer runs
telecom_batch_review.py on the batch and then `make telecom-intake FINDINGS=DIR/batch-N.json APPLY=1`.
"""
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.telecom_state_scope import R, REFUSAL, answer, load, matrix

ORDER = """Repo: {root} (run every command from there). Read docs/telecom-state-research-brief.md first: it defines the questions,
sourcing rules and the JSON item format. Do not edit repo files and do not run telecom_intake.py with --apply.

Resolve each cell below with 1-3 `provision` items, one `none_found` item (the official source that would hold the answer
was read and has nothing applicable; say what it does say) or one `blocked` item (the official source refuses retrieval).

{cells}

Rules that most often fail review:
- Official primary sources only; news, law-firm, vendor and code-mirror sites (Justia, Casetext, FindLaw) are leads, never cited.
- Respect robots.txt, 403s and crawl delays. Never work around a block: no mirrors of the same page, caches, archives,
  proxies or changed user agents. A different official source that independently states the rule is fine.
- Quotes verbatim, at most 25 words, contiguous. Agency guidance is record_type agency_guidance with document_status
  agency_guidance, never adopted. Adopted rows need an https URL. Two items from one source use the identical URL.
- A none_found must rest on the official text you read, not on a search result.
{hosts}
Write the items to {findings} (JSON array) and dry-run until nothing is rejected:

    python3 scripts/collectors/telecom_intake.py {findings} --report {report}

Final message: counts per outcome, every cell left unresolved and why, and anything a reviewer should double-check.
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', type=Path, required=True, help='directory for batch-N.md and plan.json')
    ap.add_argument('--dimension', action='append', help='dimension key (repeatable); default every core dimension')
    ap.add_argument('--status', action='append', default=None, help='cell status to include (repeatable); default not_searched')
    ap.add_argument('--batches', type=int, default=4)
    a = ap.parse_args()
    registry, provisions, _ = load()
    dims = {d['key']: d for d in registry['dimensions']}
    wanted = a.dimension or [k for k, d in dims.items() if d['priority'] == 'core']
    unknown = [k for k in wanted if k not in dims]
    if unknown:
        sys.exit('unknown dimension: ' + ', '.join(unknown))
    statuses = a.status or ['not_searched']
    rows, _ = matrix(registry, provisions)
    open_cells = [r for r in rows if r['dimension'] in wanted and r['status'] in statuses]
    # Refused hosts recorded so far, so every agent knows them before it starts.
    refused = sorted({urlparse(s['url']).netloc for st in registry['states'].values() for c in st.get('cells', {}).values()
                      if c['status'] == 'blocked' for s in c['searched'] if REFUSAL.search(s['result'])})
    states = sorted({r['state'] for r in open_cells})
    if not states:
        print('No open cells for', ', '.join(wanted), 'with status', ', '.join(statuses))
        return
    n = max(1, min(a.batches, len(states)))
    groups = [states[i * len(states) // n:(i + 1) * len(states) // n] for i in range(n)]
    a.out.mkdir(parents=True, exist_ok=True)
    plan = []
    for i, group in enumerate(groups, 1):
        cells = [r for r in open_cells if r['state'] in group]
        lines = []
        for r in cells:
            note = f" (previously {r['status']}: {answer(r)['result']})" if r['searched'] else ''
            lines.append(f"- {r['state']} `{r['dimension']}`: {dims[r['dimension']]['question']}{note}")
        findings, report = a.out / f'batch-{i}.json', a.out / f'batch-{i}-report.json'
        hosts = ('- Hosts already recorded as refusing retrieval: ' + ', '.join(refused) + '. Look for another official host.\n') if refused else ''
        (a.out / f'batch-{i}.md').write_text(ORDER.format(root=R, cells='\n'.join(lines), hosts=hosts, findings=findings, report=report))
        plan.append(dict(batch=i, findings=str(findings), report=str(report), cells=[[r['state'], r['dimension']] for r in cells]))
    (a.out / 'plan.json').write_text(json.dumps(plan, indent=1) + '\n')
    for p in plan:
        print(f"batch-{p['batch']}: {len(p['cells'])} cells, states {' '.join(sorted({c[0] for c in p['cells']}))}")


if __name__ == '__main__':
    main()
