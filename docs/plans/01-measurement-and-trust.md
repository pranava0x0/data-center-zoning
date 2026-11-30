# Direction 1 · Measure what the atlas misses

**Do this first.** Every other direction publishes more records. None of them is worth much until a reader can
be told how often the atlas finds the controlling document, how often a published field is right, and how often
"nothing found" really means nothing exists.

## Where it stands

Figures are from commit `8015d56`.

- Byte-level provenance is strong: 1,093 of 1,093 saved checksums recompute, 271 published rules pass
  `snapshot_match` and 41 pass `visual_source_check`.
- Interpretation is unmeasured. There is no precision or recall figure for document discovery, field extraction
  or effective-date handling. [schema.md](../schema.md) says so directly.
- The one recall signal is poor. In the [positive-control panel](../../output/local_search_quality.json), the
  homepage search found a mention in 23 of 103 localities already known to have a rule. Forty had no readable
  linked page and forty returned no candidate.
- Of 7,409 entries in [coverage.csv](../../output/coverage.csv), 158 have a matched source. 3,453 had limited
  discovery, 2,585 have no identified website and 1,132 failed retrieval.
- The [November 17 audit](../2026-11-17-post-claude-compass-audit.md) found that an office string is not a
  verified decision-maker: 19 of 58 office mappings were inferred, and 3,858 history rows carry the broad role
  `agency`.
- No reviewer other than the collecting agents has adjudicated any row.

## What to build

1. **A stratified audit sample.** Draw jurisdictions from the national frame by stratum: facility-marker
   tercile, government type (county, city, township, special district, tribal) and coverage status. Include
   apparent negatives and unreachable sites on purpose. Target about 150 jurisdictions; fix the seed and commit
   the draw before anyone looks at results.
2. **An independent hand search per sampled jurisdiction**, done without reading the atlas row first. Record
   the controlling document, its edition, and each data-center provision found. Store the result as
   `data/audit/<draw-id>/labels.json` with the searcher, date and time spent.
3. **Three separate scores**, each with numerator, denominator and date:
   - discovery: did the atlas find the controlling document;
   - field agreement: do pathway, district, value, unit and comparator match the hand label;
   - currency: is the edition, effective date and supersession status right.
4. **An adjudication log** for disagreements, with the outcome and who decided.
5. **A decision-maker ladder** on every rule and history row: `adopted_by`, `filed_with`, `reviewed_by`,
   `decided_by`, each with its own evidence URL or an explicit `not_established`. Export these as columns.
6. **A quote check in CI.** For each published `evidence` string, confirm it appears in the pinned source text
   at the stated locator. Fail the build on drift. Visual-review rows are checked against their review digest.
7. **A public accuracy page** in the viewer that states the three scores and what they do not cover.

## Steps

1. Write `scripts/pipeline/audit_sample.py` to draw and freeze the sample from `data/national/jurisdictions.csv`.
2. Hand-search the first 30 jurisdictions to calibrate the label schema and the time per jurisdiction.
3. Finish the sample; score with `scripts/pipeline/audit_score.py`; write `output/audit/<draw-id>.json`.
4. Add the ladder columns to `rules.json`, `permit_history.csv` and both telecom exports. Reopen the 19 inferred
   office mappings, starting with Edgewood.
5. Add the quote check to `make verify` and to the Pages workflow.
6. Add `viewer/accuracy.html` and link it from every count that could be read as coverage.

## Done when

- The sample draw, labels, scores and adjudications are committed and reproducible from a fixed seed.
- Each score is published with its denominator and stratum breakdown.
- No public row shows a decision-maker without row-level evidence.
- A deliberately altered quote fails CI.

## Risks

- **Hand search is the cost.** Budget 20 to 40 minutes per jurisdiction. Record actual time so later
  directions can price their own review.
- **The searcher is not independent if it is the same model that collected.** Use a different model family for
  the hand search, and have a person adjudicate a subsample. Say which in the published method.
- **A small sample gives wide intervals.** Report the interval; do not round a 60 to 80 percent range to a
  single number.

## Depends on

Nothing. Directions 2, 3, 4 and 9 depend on this.
