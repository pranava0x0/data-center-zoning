# Direction 4 · From permit events to case outcomes

The atlas holds 14,479 dated events. COMPASS holds none. This is the atlas's clearest advantage, and it is not
yet usable for the questions people ask: how long did approval take, what was decided, who voted, and what
conditions were attached.

## Where it stands

- 14,479 events resolve to 5,654 permit keys: 245 active, 1,895 historical and 3,514 with status unconfirmed.
- 4,697 events are not permits (airspace studies, notices, filings).
- The mix is skewed. Iowa contributes 4,635 rows, almost all air construction permits. Loudoun contributes
  1,933. Air permits are 5,489 rows; land use and zoning is 723, of which 435 are in Virginia.
- [case_timelines.json](../../output/case_timelines.json) links 5,793 rows into 1,345 groups by exact file
  number only.
- Title basis: 100 official titles, 14,159 record type plus identifier, 220 type only.
- Several states have history rows with no county assigned; see
  [permit_geography_quality.json](../../output/permit_geography_quality.json).
- Status strings are raw: 433 distinct values, 321 distinct date roles.

## What to build

1. **A stage ladder for discretionary land-use cases**: pre-application, filed, accepted as complete, staff
   report, planning commission, governing body, decision, appeal or litigation. Each stage keeps the agency's
   own status string next to the normalized stage.
2. **An outcome field** with a closed vocabulary: approved, approved with conditions, denied, withdrawn,
   deferred, pending, unknown. Set only from a decision record, never inferred from a later building permit.
3. **Durations** computed between named stages, published with the count of cases behind each figure and the
   share of cases missing a start or end date.
4. **Vote records** for governing-body decisions: body, date, motion, tally, and members by name where the
   minutes give them.
5. **Conditions of approval** as structured rows: topic (noise, water, generators, buffers, traffic, phasing,
   community payments), the text, and the source page.
6. **Project grouping** across registers. Today links need an exact file number. Add a reviewed link table that
   ties a rezoning, its site plan, its building permits and its state air and water permits to one project,
   with the basis for each link stated.
7. **Status resolution** for the 3,514 unconfirmed keys, worked by register: where the register publishes
   expiry or final inspection, read it; where it does not, mark the register as not reporting status.
8. **Local registers for the 102 queued localities.**

## Steps

1. Define the stage and outcome vocabularies in `data/history/vocab/` with examples and negative examples.
2. Map the 433 status strings to stages for land-use rows first. Keep unmapped strings visible.
3. Add meeting-minutes and agenda collectors for the ten jurisdictions with the most land-use cases; extract
   decisions, votes and conditions with page citations.
4. Write `scripts/pipeline/case_outcomes.py` to produce `output/cases.csv` (one row per case) and
   `output/case_conditions.csv`.
5. Build `data/history/project_links.csv` by review, starting with Loudoun, Prince William and Maricopa.
6. Geocode unassigned rows where the record gives an address; otherwise label them unassigned.
7. Add a case view to the viewer: stages on a line, the decision, the vote, the conditions.

## Done when

- Each land-use case in the ten target jurisdictions has a stage sequence and an outcome or an explicit unknown.
- Duration figures state their case count and missing-date share.
- Every vote and condition cites a page.
- Unconfirmed status drops, or the remaining keys are attributed to registers that do not publish status.

## Risks

- **Survivorship.** Registers show issued permits more reliably than denials and withdrawals. An approval rate
  from an issued-permit register is meaningless. Compute rates only where the register lists all filings.
- **Selection.** Rows are in the atlas because they were tied to a data center. They are not a sample of all
  land-use cases.
- **Applicant identity.** Shell entities hide the operator. Record the applicant as filed; do not attribute to
  an operator without a cited link.
- **Named officials.** Publish votes only from official minutes, and only the vote.

## Depends on

Direction 1 for the decision-maker ladder. Feeds direction 9 (time-to-decision and condition analysis) and
direction 10 (dossiers).
