# Research brief: fiber and telecom requirements by state and territory

Use this brief for every batch of the per-state matrix (`data/telecom/state_scope.json`). It is written for a research agent or a person; the output goes through `scripts/collectors/telecom_intake.py`, which re-fetches and re-checks every quote.

The frame contains 50 states, DC and the five inhabited territories. For compatibility, `state` and the `state` jurisdiction type include territorial governments. Establish each territory’s actual governing and permitting authorities; do not assume state/municipal divisions apply. An open cell cannot be resolved by a lead alone.

## The five core questions (one cell each per area)

| dimension | Question | Typical official source |
|---|---|---|
| `dot_row_permit` | What does the state transportation agency require before fiber or telecom lines go in state highway right-of-way? Permit requirement, utility accommodation rule, minimum cover depth, longitudinal limits, agreements, fees. | State administrative code chapter on utility accommodation / highway encroachment; DOT utility permit manual |
| `local_row_authority` | What state law sets or limits city and county authority over telecom use of local streets: consent, permits, fees or compensation caps, franchises, decision deadlines? | State code: telecommunications ROW statute, municipal powers chapter, PUC rules |
| `broadband_row_access` | Does state law give broadband or fiber providers special ROW access (e.g. DOT ROW at no cost, longitudinal access to limited-access highways), or require dig-once, joint trench or conduit? | Broadband office statute, DOT broadband/dig-once law |
| `dc_network_tax` | Does the state data center tax incentive cover fiber, cabling, conduit or network equipment, and on what terms? | Sales/use tax exemption or abatement statute for data centers |
| `dc_specific_row` | Is there a state law, rule or directive on telecom, fiber, easements or ROW written specifically for data centers? | Statutes, executive orders, agency rules naming data centers |

## Rules

- Official primary sources only: state legislature or code sites, state administrative code, agency sites (.gov, .us, official state hosts). News, law-firm and vendor pages are leads, never the cited source.
- Each cell resolves to one of: 1–3 `provision` items (the most important requirements, not every subsection); a `none_found` item (you read the official source that would contain the answer and it has nothing applicable; say what it does say); or a `blocked` item (the official source cannot be retrieved: robots.txt, 403, JavaScript-only).
- A data center tax incentive that exists but names no network, cabling or fiber equipment is `none_found` for `dc_network_tax`, with the statute cited. A state with no data center incentive at all is `none_found` citing the tax code chapter checked.
- Quotes: at most 25 words, verbatim, no ellipses, contiguous in the source text. PDF: give the PDF page number. For a `data_center_specific` row, the quote or nearby text (within 1,500 characters) must use the words "data center" (or "data storage center").
- `scope_class` is `general` unless the text is written for data centers; a general row's quote must not contain "data center", "large load" or "MW".
- Plain-English `title` (under 80 characters), `brief` (one sentence a reader can act on) and `summary` (1–2 sentences, including the main limit or exception). Say what the rule does not do when that matters (a tax exemption does not grant ROW).
- Verify before you hand off: run `python3 scripts/collectors/telecom_intake.py <file>` (dry run; writes nothing). Fix or drop anything it rejects.

## Item format (JSON array)

```json
{"kind": "provision", "state": "GA", "dimension": "dot_row_permit",
 "url": "https://...", "source_title": "Ga. Comp. R. & Regs. 672-11-.03, Utility accommodation", "format": "html",
 "quote": "verbatim, at most 25 words", "page": null,
 "jurisdiction": "Georgia", "jurisdiction_type": "state", "geoid": "13", "record_type": "regulation",
 "title": "...", "brief": "...", "summary": "...", "locator": "Rule 672-11-.03(2)", "category": "ROW occupancy",
 "issuer": "Georgia Department of Transportation", "scope_class": "general", "scope_basis": "General rule for all utilities; not written for data centers.",
 "status_reported": "Rule text as published on the retrieval date", "document_status": "adopted", "effective": null}

{"kind": "none_found", "state": "GA", "dimension": "dc_specific_row", "url": "https://...", "source_title": "...",
 "result": "Searched the Georgia Code and GDOT rules for data center telecom or ROW provisions; the only data center statute (O.C.G.A. 48-8-3(68.1)) is a sales tax exemption."}

{"kind": "blocked", "state": "SC", "dimension": "dc_network_tax", "url": "https://...", "source_title": "...", "result": "robots.txt disallows retrieval"}
```

A reviewer correcting an earlier answer adds `"replaces": true` to a `none_found` or `blocked` item; it withdraws the cell's earlier answers. Without it a `blocked` result never overrides a `none_found`.

`record_type`: statute, regulation, agency_guidance, executive_directive, ordinance. `document_status`: adopted, agency_guidance, official_announcement, filed_proposal (held; add `hold_reason`). Categories in use: ROW occupancy, Excavation, Fees and compensation, Restoration, Franchise, Small cell and wireless, Pole and conduit access, Traffic control, Bonds and insurance, Utility capacity, Easements and agreements, Data center network equipment, Data center fiber infrastructure.

## Running a research round

Every step is a script, so a round can be repeated by a person or by agents:

1. **Plan.** `make telecom-plan OUT=dir [DIM=small_wireless] [STATUS=blocked] [BATCHES=4]` writes `dir/batch-N.md`, a self-contained work order per batch (the open cells, the hosts already known to refuse retrieval, where to write findings), and `dir/plan.json`.
2. **Research.** One researcher per work order writes `dir/batch-N.json` and dry-runs it with `telecom_intake.py --report dir/batch-N-report.json` until nothing is rejected. Researchers never apply.
3. **Review.** `make telecom-review FINDINGS=dir/batch-N.json PLAN=dir/plan.json BATCH=N` prints a review sheet: unresolved planned cells, rejected items, and items to read closely (no-match or blocked answers that lean on search leads, hosts that are not plainly official, duplicates of existing rows, cells answered two ways). It exits 1 while cells are unresolved or items are rejected. The reviewer reads the flagged items against the source, edits or drops them, and reruns the dry run.
4. **Apply.** `make telecom-intake FINDINGS=dir/batch-N.json APPLY=1` archives sources, adds rows, updates the registry, and rebuilds the matrix and report.
5. **Validate.** `make telecom-scope` runs the matrix and row checks (the same publication rules the site build enforces) and the unit tests. `make build` runs the full build, the publication tests and the browser checks before a commit.
6. **Independent check.** `make telecom-sample OUT=sample.md SINCE=<last reviewed commit>` draws a seeded sample of new rows and no-match or blocked answers (add `FLAGS="STATE:DIMENSION ..."` for cells a reviewer doubted). A different model or person checks each entry against the archived text and the live official source and returns CONFIRMED, CHANGE or REMOVE; corrections go back through intake or a reviewed data edit.
7. **Full validation.** `make telecom-validation` reports how many rows and answers have a current independent check in `data/telecom/validation.json`; `make telecom-validation OUT=dir` writes every unchecked entry into checker batches. Review the checker's verdicts (set `"skip": "reason"` on any you reject), apply them with `scripts/pipeline/telecom_apply_verdicts.py VERDICTS.json --apply` (answer changes go back through intake with `replaces`), then record `VERDICTS.applied.json` with `scripts/pipeline/telecom_validation_ledger.py record ... --checker NAME`; an edit to a row later puts it back in the queue. `make telecom-live-check OUT=dir` re-fetches every cited source (robots.txt honored) and lists quotes no longer in the live text: leads for review, not automatic changes.
