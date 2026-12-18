# Evaluation and expansion plan · November 29, 2026

This is a plan, not a release. It evaluates the atlas at commit `8015d56`, compares it with NLR's COMPASS,
lists what is unfinished, and sets out eleven directions of expansion. Each direction has its own file with
steps and acceptance checks. This is the original evaluation; current implementation status is tracked in [backlog.md](../../backlog.md). The independent audit infrastructure and operating playbook were added December 18; the independent searches remain pending.

## Verdict

The atlas is a credible research tool and not yet a dataset others can rely on. Its provenance discipline is
better than anything comparable: every published row has a pinned source, a quote and a locator, and
unknowns are shown as unknown. Its two weaknesses are coverage in the places that matter most and the absence
of any measured accuracy. The one recall signal it has is poor: a homepage search found a mention in 23 of
103 localities already known to have a rule.

It should not try to out-scale COMPASS. It should be the validated, dated, outcome-linked record for
data centers that COMPASS does not produce, published in a form COMPASS users can load.

## What is here

| Collection | Count | What the count is |
|---|---:|---|
| Published rules and requirements | 312 | Provisions, across 172 locations; 18 more are held |
| of which adopted | 221 | The rest are agency guidance (84), adoption summaries (6), one issued permit |
| of which data-center specific | 222 | 192 are both adopted and data-center specific |
| Coded zoning pathways | 52 | On 49 rules |
| Moratorium and pause rows | 22 | Most without a recorded end date |
| Permit-history events | 14,479 | Not permits |
| Distinct permit keys | 5,654 | 245 active, 1,895 historical, 3,514 status unconfirmed |
| Federal events | 2,034 | 45 distinct federal permits; a subset of history |
| Case timelines | 1,345 | Groups linking 5,793 rows by exact file number |
| Telecom right-of-way requirements | 42 | Plus 6 held; 35 instruments and 60 dated actions |
| National frame | 7,409 | Coverage entries; 158 have a matched source |

Around the data: per-state collectors with offline replay (55 of 55 pass), a single-file viewer with a map
and territory insets, a national directory, browser tests at four viewports with action budgets, hash checks
(1,093 of 1,093), a Pages deployment gated on validation, and a reproduced audit of five NLR workbooks
(34,466 feature rows).

## Compared with NLR's COMPASS

COMPASS is NLR's open-source pipeline that finds local ordinance documents and extracts features with
language models. Its published datasets cover wind, solar, geothermal electricity, geothermal heat pumps and
high-voltage transmission. See [compass.md](../compass.md) for the audited detail.

| Dimension | COMPASS | This atlas | Who is ahead |
|---|---|---|---|
| Subject | Five energy technologies released; code modules for gas plants, pipelines, wells | Data centers; telecom right-of-way pilot | Different scopes |
| Data centers | Listed as in development on November 15. Its release notes show a data-center extraction module added in v0.33.0, dated November 21; no dataset found | 312 reviewed provisions | Atlas, for now |
| Scale | 34,466 feature rows; search manifests of 9,835 to 39,314 jurisdictions | 312 provisions; 158 matched sources | COMPASS, by two orders of magnitude |
| Method | Automated discovery and decision-tree extraction | Agent-assisted collection, each row reviewed and pinned | Trade-off: scale against care |
| Measured accuracy | Published: discovery precision 70 to 100 percent and recall 61 to 92 percent by technology; solar extraction 84 percent | None published. One positive-control panel: 23 of 103 | COMPASS |
| Provenance per row | Source URL, section, year; verbatim text field added recently | URL, locator, quote, source hash, retrieval time, document status, scope class | Atlas |
| Unknowns | Searched-jurisdiction file; warns unlisted places may have ordinances | Coverage status per jurisdiction; holds; null kept apart from zero | Atlas, slightly |
| Structured values | Value, units, feature per row | Thresholds in JSON on 73 of 312 rows; no feature dictionary | COMPASS |
| Dates and versions | Ordinance year; annual snapshot | Adoption, effective, expiry fields, mostly empty; pinned editions | Neither is good |
| Permit history and outcomes | None | 14,479 events, timelines, status buckets | Atlas; this is the differentiator |
| Other approvals | Not in scope | Water, air, stormwater, aviation, federal rows | Atlas |
| State-level rules | In workbook; omitted from GIS product | 84 state rows; no preemption layer | Even |
| Geometry | Local shapes for modeling | Counties and place points | COMPASS |
| Downstream use | Feeds NLR's siting and supply-curve models | Viewer and CSV | COMPASS |
| Release practice | Versioned, DOI, CC BY 4.0, annual | One edition; no DOI | COMPASS |
| Institution | National lab, DOE-funded, many maintainers | One maintainer with AI agents | COMPASS |

Three conclusions follow.

1. **The window on data-center ordinances is closing.** If NLR ships a data-center dataset, the atlas's
   ordinance table stops being unique. Verify the v0.33.0 module first thing in the next session: what it
   extracts, and whether a dataset is announced. The release year was inferred from context, not read.
2. **What stays unique is what COMPASS does not attempt:** hand-reviewed labels, dated editions and
   moratoria, permit history and outcomes, the non-zoning approvals, and telecom right-of-way.
3. **Those hand-reviewed rows are worth more as a validation set than as a competing product.** NLR
   publishes precision and recall against labeled documents. A few hundred independently reviewed
   data-center provisions with quotes and locators is exactly that kind of label set.

## What is left from the current scope

From the [November 17 audit](../2026-11-17-post-claude-compass-audit.md), the README and `issues.md`:

- No measured recall, precision or expert review. No independent stratified audit of negatives.
- Decision-maker attribution is partly inferred; role evidence is not a public column.
- No COMPASS-style feature table, feature dictionary or importable sample.
- Eight published rows have no GEOID.
- 3,514 permit keys have unconfirmed status. History is skewed by register access (Iowa air permits are a
  third of all rows).
- 102 leading localities have no matched local register.
- Telecom: 9 of 323 Virginia entries reviewed; road control established for one; Leesburg blocked; six rows
  held; Ohio and Texas barely started.
- Townships outside the sample, special districts, tribal territories, water service areas and parcel
  overlays are thin.
- No refresh schedule, no second edition, no per-locality refresh command.
- The evidence cache is not hosted; a fresh checkout cannot rebuild without a hand-carried bundle.
- No single backlog.

## Directions

| # | Direction | What it adds | Size | Needs |
|---|---|---|---|---|
| [1](01-measurement-and-trust.md) | Measure what the atlas misses | Stratified audit, three accuracy scores, decision-maker ladder, quote check in CI | M | — |
| [2](02-compass-interoperable-release.md) | A release other tools can load | Feature dictionaries, five linked tables, manifest, DOI | M | 1 |
| [3](03-ordinance-depth-and-change-tracking.md) | Cover the places that matter, and track change | Hotspot target list, full pathway tables, dated editions, moratorium register, redlines | L | 1 |
| [4](04-case-outcomes-and-timelines.md) | From permit events to case outcomes | Stage ladder, outcomes, durations, votes, conditions, project links | L | 1 |
| [5](05-telecom-right-of-way.md) | Finish telecom right-of-way | Road control, full Virginia review, Ohio and Texas transfer | M | 1, 2 |
| [6](06-adjacent-approvals.md) | The approvals zoning does not decide | Water, air, electric service, state law, federal; approvals matrix | L | 3 |
| [7](07-onsite-power-and-other-uses.md) | On-site power and neighboring uses | Use classification, battery storage, gas, nuclear, crypto mining | M | 2, 3, 6 |
| [8](08-site-screening-joins.md) | Join rules to places and sites | Jurisdiction spine, point lookup, district geometry, reuse screen, envelope checks | L | 2, 3, 6 |
| [9](09-policy-analysis.md) | Policy analysis | Ten analyses with briefs and tables | M | 1, 3, 4, 6 |
| [10](10-audiences-and-distribution.md) | Reach the people who would use it | Briefs, change feed, query interface, clause library, corrections | M | 1 to 4 |
| [11](11-operations-and-refresh.md) | Keep it current and affordable | Playbook, cadence, change detection, editions, hosted cache, cost ledger | S to M | — |

Sizes are relative: S is days, M is one to two weeks of sessions, L is several weeks. Review time, not
compute, sets the pace; direction 1 measures it.

## Order

**Phase 0, first session.** Check the COMPASS data-center module. Create the backlog. Start the cost ledger.

**Phase 1, foundation.** Directions 1 and 11, then a small valid release under direction 2. Nothing else
should publish more rows until accuracy is measured.

**Phase 2, depth.** Directions 3 and 4 on a shared target list of high-concentration jurisdictions.
Direction 5 in parallel; it touches separate files.

**Phase 3, breadth.** Directions 6 and 7.

**Phase 4, use.** Directions 8, 9 and 10. Analyses A and C in direction 9 can ship at the end of phase 2.

Directions 1, 5 and 11 touch disjoint files and can run in separate sessions at once. Directions 3 and 4
share the target list and should agree on it before either starts.

## Who benefits

Planners drafting ordinances, elected officials and staff, state legislators, community groups, site
selection teams, utilities, fiber providers, economic development offices, journalists, researchers, national
labs and attorneys. [Direction 10](10-audiences-and-distribution.md) maps each to the question they bring and
the product that answers it.

The strongest near-term fits are planners (hundreds of jurisdictions are writing these ordinances now with
few comparables), community groups (no plain-language source says who decides and when), and the COMPASS team
(validation labels for a module they are building).

## Policy analysis worth doing

[Direction 9](09-policy-analysis.md) specifies ten. The four with the widest use:

1. **What adopted data-center ordinances contain**, as a provision-by-jurisdiction grid with numeric
   distributions.
2. **Moratoria: spread, duration and what replaces them.**
3. **Time to decision by pathway**, which no public source reports.
4. **State limits on local authority**, enacted and pending, as a matrix.

Two more become possible once the approvals layers exist: how many bodies must approve one project and where
their timelines stack, and whether the jurisdictions with the most planned capacity have adopted standards.

## Rules that carry over to every direction

- A count states its unit and its denominator.
- Nothing found is not nothing exists.
- Guidance, applications, decisions and adopted text stay distinguishable.
- A county is not its municipalities; a location is not an author.
- No row is published without a pinned source and a locator.
- Collections and technologies are never summed.

## Sources for this plan

Repository state was read directly. COMPASS release notes, dataset pages and adjacent trackers were checked
on the web on November 29, 2026; several OpenEI pages did not load, and items that could not be confirmed
are marked as such above. The audited COMPASS detail in [compass.md](../compass.md) is dated November 15.
