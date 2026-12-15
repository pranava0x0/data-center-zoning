# Research-agent intake

Research subagents do not edit the rule tables. Each one writes JSON Lines into
`data/ordinance/research_intake/<date>/agent-N.jsonl`, one object per target. The main session promotes
findings into `data/ordinance/target_reviews.json`, rules and pathways only after the rows pass
[`validate_research_intake.py`](../scripts/ordinances/validate_research_intake.py).

## Row schema

| Field | Notes |
|---|---|
| `target_id` | A row of `data/ordinance/targets.csv` |
| `proposed_status` | One of the target statuses in [ordinance-depth.md](ordinance-depth.md) |
| `reason` | What was found, in a sentence or two |
| `sources_checked` | `[{url, http_status, note}]`, every URL tried, including refusals |
| `candidate_rules` | `[{source_url, quote, locator, dc_specific, rule_kind, districts, adopted, ordinance_no}]` |
| `pending` | `[{source_url, stage, summary}]` for drafts and hearings |
| `researched_at` | ISO timestamp |

`districts` is `[{district, path}]`, with `path` one of `by_right`, `conditional`, `special_use`, `prohibited`, `silent`.
`adopted` is `YYYY-MM-DD` or null.

## Validation

```bash
python3 scripts/ordinances/validate_research_intake.py data/ordinance/research_intake/2026-12-14            # structure only
python3 scripts/ordinances/validate_research_intake.py data/ordinance/research_intake/2026-12-14 --fetch    # + quotes, pins sources
python3 scripts/ordinances/validate_research_intake.py data/ordinance/research_intake/2026-12-14 --offline  # replay pinned sources
```

- Structure checks run offline: schema, enums, known target id, no duplicate target, quote of 8 to 40 words, a
  data-center term in every `dc_specific` quote (the same vocabulary as `pipeline/scope_audit.py`), ISO dates.
- Status must match the evidence. `pathway_table` needs a data-center rule with coded districts, `partial` a
  data-center rule, `no_dc_provision_found` no data-center rule, `pending_only` a pending item in the row, in
  `pending.json`, or a prior `pending_only` review.
- `--fetch` downloads each candidate rule's `source_url` once, through `lib.net` (robots.txt, one user agent, no
  alternate route after a refusal), stores the bytes under `cache/research-intake/<sha256>` and pins
  `url -> sha256` in `sources.lock.json` beside the intake. The quote must occur in the page text after folding
  case, whitespace, typographic quotes and dashes, and PDF line-break hyphens.
- `--offline` reads only pinned bytes. A re-run gives the same `validation.json` as the run that wrote the lock;
  [`tests/test_research_intake.py`](../tests/test_research_intake.py) checks this.
- A refused or failed fetch is a verdict (`fetch failed: ...`), not a reason to try another transport.
- If a pinned source's bytes are missing from the store (a fresh clone: `cache/` is not committed), `--fetch`
  downloads it again but keeps the pin; if the page now hashes differently the rule fails with
  `source changed` until a reviewer re-checks it and edits the lock.
- A run without `--fetch`/`--offline` writes `validation.structure.json`, so it never overwrites recorded quote
  verdicts.

Verdicts: `accepted`, `structure_ok` (no quote pass requested), `rules_rejected` (row fine, a rule failed),
`rejected`. The script exits 1 if any row or rule is rejected.

Passing validation means the quote is on the cited page. It does not mean the page is the adopted, in-force text;
that judgment, and coding districts into `pathways.csv`, stays with the reviewing session.
