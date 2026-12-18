# Backlog

One list of open work, as [plan 11](docs/plans/11-operations-and-refresh.md) asks. Resolved UAT issues stay in
[issues.md](issues.md); the eleven expansion directions and their acceptance checks are in [docs/plans](docs/plans/README.md).
Mark items done with a date; do not delete them.

## High

- **Telecom validation upkeep**: the December 14 baseline has independent checks recorded in
  `data/telecom/validation.json`. The [December 18 round](docs/2026-12-18-data-center-fiber-burndown.md) adds two provisions
  and edits one held Page row; all three await [independent review](data/telecom/research/2026-12-18/independent-review/batch-1.md). Keep it current: `make telecom-validation`, and rerun
  `make telecom-live-check` quarterly; its last run found Vermont and Texas statute hosts no longer checkable.
- **Audit infrastructure**: done 2026-12-18: frozen 150-entry draw across 42 strata, blind worksheet, validated scoring and adjudication linkage, public audit page and checksummed downloads; `make audit`. [Protocol](docs/accuracy-audit.md). Searches and scores remain pending.
- **Rebuild cache restoration**: done 2026-12-18: restored 98 missing pinned files supporting 75 published ordinance records and the moratorium register from older local worktrees, accepting only exact hash matches. The new preflight prevents incomplete caches from changing research outputs.
- **Measure what the atlas misses** ([plan 1](docs/plans/01-measurement-and-trust.md)). No measured recall, precision or
  expert review; no independent stratified audit of negatives. The telecom sample loop (`make telecom-sample`) is the
  model: extend it to ordinance rows and publish the scores.
- **NLR COMPASS module check**: done 2026-12-18: verified the tagged schema, extractor and configuration in v0.33.0. [Findings and primary sources](docs/2026-12-18-compass-data-center-module.md). A released data-center dataset was not established; continue checking upstream dataset announcements.
- **Telecom: decide the codes.ohio.gov robots policy.** Its robots.txt is one malformed line,
  `User-agent: * Disallow: /`. Python's parser allows retrieval; the evident intent is disallow-all. 16 published Ohio
  rows depend on it. Deferred by the maintainer on 2026-12-07 ("leave for now").

## Medium

- **Data center fiber state burndown**: two additions retained 2026-12-18 for TX and SC; Page AZ draft updated.
  [Eleven-state review and follow-up queue](docs/2026-12-18-data-center-fiber-burndown.md) tracks PA scanned adopted texts,
  GA blocked final text, AL redline/final reconciliation, IN local adoption evidence, AZ Council action, TX current-law
  reconciliation, SC separate incentive text and WA urban/rural definitions. This is a bounded research pass, not state completeness.

- **Telecom state matrix follow-ups**: done 2026-12-11: WA `dc_specific_row` and MS `small_wireless` answered from
  official text; the ten plausibility-only none_found answers re-read; CT 16-50aaa has no 2025 amendment. Still open:
  - MS small wireless rests on bill-status titles, not the compiled Code; NM 63-9I compiled text unreadable (JavaScript host).
  - CT 2026-session acts unchecked (cga.ct.gov act index refuses automated access); AR Act 548 rows rest on the engrossed bill.
  - Vermont's legislature site now disallows robots; two archived VT sources can no longer be re-checked.
  - Texas statutes site now loads by script; Local Gov't Code ch. 284 rows cannot be re-checked live.
- **Birmingham data center ordinance**: news reports say the council adopted it on June 9, 2026; the row is held on the May 2026 redline. Find the adopted text on an official host.
- NJ N.J.A.C. 16:25: archived courtesy copy shows expiry Feb 1 2023; readopted 2023 and NJDOT lists a July 2025 adoption. Archive the current text; NJ dot_row_permit rows and NJ dc_specific_row rest on it.
- NM 17.4.2 NMAC currency unchecked (srca.nm.gov 403). Los Lunas Ord. 479 adoption unconfirmed (held).
- Bluefield VA: council vote tentatively Dec 8, 2026; outcome unconfirmed; recheck before keeping "not adopted".
- Hanover Iron Horse: Planning Commission recommended approval 5-2 on Aug 20, 2026; no Board vote found; June 1 proffers may be superseded.
- **Telecom local rows**: Phoenix ch. 5C and Allen ch. 13 currency unverified (phoenix.municipal.codes 403). Local yield
  is limited because Municode, American Legal, eCode360 and Code Publishing refuse retrieval; prefer city-hosted PDFs.
- **Finish telecom right-of-way** ([plan 5](docs/plans/05-telecom-right-of-way.md)): Virginia review (9 of 323 entries),
  road control, Leesburg blocked, six held rows, Ohio and Texas transfer.
- **A release other tools can load** ([plan 2](docs/plans/02-compass-interoperable-release.md)): feature dictionary,
  linked tables, manifest, DOI.
- **Permit history quality**: 3,514 keys with unconfirmed status; Iowa air permits are a third of rows
  ([plan 4](docs/plans/04-case-outcomes-and-timelines.md)).
- **Coverage where it matters**: 102 leading localities have no matched local register
  ([plan 3](docs/plans/03-ordinance-depth-and-change-tracking.md)).
- **Operations playbook and contributor path**: done 2026-12-18: [refresh playbook](REFRESH.md), [contributor guide](CONTRIBUTING.md), and preflight guard for incomplete ordinance caches.
- **Operations** ([plan 11](docs/plans/11-operations-and-refresh.md)): refresh schedule, per-locality refresh command,
  scheduled change detection, a hosted evidence cache so a fresh checkout can rebuild.

## Low

- Eight published rows have no GEOID.
- Decision-maker attribution is partly inferred; make role evidence a public column.
- Directions 6 to 10 (adjacent approvals, on-site power, site joins, policy analysis, audiences) after 1 to 4.
- UAT runs desktop Chromium with viewport emulation only; no physical Safari or screen-reader pass.

## National completion and COMPASS integration · December 18

- Exhaustive local research requested for all 50 states, DC and five inhabited territories. The machine-readable national research reconciliation explicitly establishes **0/56 exhaustive**, with 272 priority targets and the full Census/government frame retained as inputs. Geographic and replay checks are separate.
- Offline replay: 55/55 registered history jurisdictions pass; MP has no reviewed history series and is an explicit gap. The telecom matrix now covers all 56 areas. A bounded territory pass adds the posted CNMI regulation and USVI agency instructions; Guam/Puerto Rico sources were blocked and 21 territory core cells remain unanswered. All new claims and block answers await independent review.
- COMPASS v0.34.0 schema pinned with upstream license; numeric candidate adapter and feature comparison viewer implemented. Independent full-excerpt review and actual upstream/hosted ingestion remain open.
- Antigravity PR 16 reviewed in the adjacent twin project: nine tests pass, but Python/browser ordinance verdict parity has unresolved issues. See the dated review before importing modeled results or presets.

- **Territory telecom frame and source pass**: 2026-12-18: expanded the matrix from 51 to 56 areas, verified the CNMI 2025 codification and USVI posted application text, retained two retrieval blocks and an American Samoa application-center lead. See [scope and limitations](docs/2026-12-18-territory-telecom-review.md); this does not close exhaustive local research.
