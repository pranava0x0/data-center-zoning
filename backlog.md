# Backlog

One list of open work, as [plan 11](docs/plans/11-operations-and-refresh.md) asks. Resolved UAT issues stay in
[issues.md](issues.md); the eleven expansion directions and their acceptance checks are in [docs/plans](docs/plans/README.md).
Mark items done with a date; do not delete them.

## High

- **Measure what the atlas misses** ([plan 1](docs/plans/01-measurement-and-trust.md)). No measured recall, precision or
  expert review; no independent stratified audit of negatives. The telecom sample loop (`make telecom-sample`) is the
  model: extend it to ordinance rows and publish the scores.
- **Check NLR COMPASS's data-center module** ([plans README](docs/plans/README.md)). Verify what v0.33.0 extracts and
  whether a dataset is announced; it decides how unique the ordinance table stays.
- **Telecom: decide the codes.ohio.gov robots policy.** Its robots.txt is one malformed line,
  `User-agent: * Disallow: /`. Python's parser allows retrieval; the evident intent is disallow-all. 16 published Ohio
  rows depend on it. Deferred by the maintainer on 2026-12-07 ("leave for now").

## Medium

- **Telecom state matrix follow-ups** (from the 2026-12-07 independent validation):
  - WA `dc_specific_row` is blocked (app.leg.wa.gov disallows retrieval); find another official source.
  - MS `small_wireless` is blocked; the official code is published only through a JavaScript vendor site.
  - Ten none_found answers (CA, SD, VT, WY x2, AK, HI, AL, IA, NJ) were confirmed on plausibility, not re-read.
  - CT 16-50aaa: check the 2026 Supplement. AR, GA, PA session-law rows: check against codified text.
  - NM and OK small wireless rows cite 2018 enrolled bills, not the compiled code.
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
- **Operations** ([plan 11](docs/plans/11-operations-and-refresh.md)): refresh schedule, per-locality refresh command,
  scheduled change detection, a hosted evidence cache so a fresh checkout can rebuild.

## Low

- Eight published rows have no GEOID.
- Decision-maker attribution is partly inferred; make role evidence a public column.
- Directions 6 to 10 (adjacent approvals, on-site power, site joins, policy analysis, audiences) after 1 to 4.
- UAT runs desktop Chromium with viewport emulation only; no physical Safari or screen-reader pass.
