# Direction 3 · Cover the places that matter, and track change

Reach complete ordinance coverage for the jurisdictions where data centers are concentrated, and turn the
point-in-time snapshot into a dated record of amendments and moratoria.

## Where it stands

- 312 published provisions across 172 locations. The top states are Virginia (45), Pennsylvania (29), Georgia
  (15) and Texas (14).
- Texas lists 561 facilities and has 14 provisions. California lists 343 and has 9.
- Only 49 rules have a coded zoning pathway (52 pathway rows).
- Dates are thin: of 330 research rows, 24 have an adoption date, 17 an effective date and 2 an expiry.
- 22 rows concern a moratorium or pause; most have no recorded end date.
- 102 leading localities sit in the [follow-up queue](../../output/priority_local_backlog.csv) with no matched
  local action.
- Some code publishers refuse automated retrieval. 1,132 coverage entries failed retrieval.

## What to build

1. **A hotspot target list**: the counties and municipalities that together hold 80 percent of mapped facility
   markers, plus every locality in the follow-up queue. This is the denominator for "ordinance coverage".
2. **A complete pathway table for each target**: every zoning district where a data center is addressed, with
   the pathway (by right, special exception, conditional use, prohibited, pause), the size or load trigger and
   the source row. A district the code is silent on is recorded as silent, not as permitted.
3. **Dated editions.** For each provision: adoption, effective and expiry dates where the instrument supports
   them, the ordinance number, and a link to the edition it replaced.
4. **A moratorium register**: start, stated end, extensions, what it pauses (applications, approvals, a named
   district), grandfathering terms, and what replaced it. One row per action so an extension is its own event.
5. **Amendment redlines.** When a pinned source changes, store the old and new text and a passage-level diff.
   Show the diff in the viewer with both dates.
6. **A pending-change queue**: agenda items, drafts and hearings that could change a published provision. Kept
   out of the published table and labeled as not adopted.
7. **Manual-capture workflow** for publishers that block retrieval: a person saves the page, the file is hashed
   and pinned like any other source, and the capture method is recorded.

## Steps

1. Build the target list from `data/national/hotspots.csv` and the backlog; commit it with its cutoff.
2. Work the list in facility-count order: Texas, California, Georgia, Arizona, Illinois and Ohio metros first,
   since Virginia is furthest along.
3. Extend `data/pathways.csv` with a `silent` value and a `trigger` column; backfill the 49 coded rules.
4. Add `adopted`, `effective`, `expires`, `ordinance_no` and `supersedes` to the export and require an explicit
   `unknown` in place of a blank.
5. Create `data/moratoria.json` from the 22 existing rows; research end dates and extensions.
6. Extend the pin check so a changed source opens a review item with a diff instead of only failing.
7. Add an "amended since" filter and a moratorium timeline to the viewer.

## Done when

- Every target jurisdiction has a pathway table or a recorded reason it could not be completed.
- Every moratorium has a start date and either an end date or `open as of <date>`.
- A changed source produces a stored diff and a review item.
- Coverage is stated as "N of M target jurisdictions", never as a count of rows.

## Risks

- **Vintage and vesting.** Loudoun shows that the ordinance in force, prior approvals and town limits all change
  the answer. Record the edition; do not present one as "the" rule.
- **Use-table codes differ.** Henrico's "P" means provisional use permit. Never normalize a code without
  reading the legend.
- **Flattened redlines include deleted text.** Read amendments as redlines.
- **Scale.** At 20 to 40 minutes of review per jurisdiction, a few hundred targets is weeks of review time.
  Use the time measured in direction 1 to plan.

## Depends on

Direction 1 for the review-time estimate and the accuracy scores. Feeds directions 2, 4 and 9.

## Status, 2026-11-30: every item checked

Built; method in [ordinance-depth.md](../ordinance-depth.md).

| Plan item | Status |
|---|---|
| Hotspot target list | Done: 272 targets frozen with cutoff 2026-11-29 |
| Pathway table per target | Every target reviewed: 43 of 272 have a table; 125 of 272 have a table or a recorded reason none applies; 111 blocked by code publishers or robots.txt (need a hand-saved page); 17 pending only |
| `silent` value and `trigger` column | Done, with logged review of every pathway change |
| Dated editions with explicit `unknown` | Done for every rule; supersedes links remain rare (0) |
| Moratorium register | Done: 24 measures, 31 actions, 20 matched to archived text, 10 with verified start and end |
| Policy tracker cross-reference | Done: 19 of 24 measures link to their tracker record by stored id; no copy of the tracker is kept |
| Amendment redlines | Done as review items with passage diffs and both retrieval dates, shown on the static moratorium page |
| Pending-change queue | Done: 31 items, never published as law |
| Manual capture | Done (tool); no captures made yet. Prince William, Kansas City and most Texas, California and Georgia codes need one |
| "Amended since" filter | Done in the ordinance view ("Adopted or effective since") |
| Moratorium timeline | Done as a static page linked from the published atlas, not inside the interactive map |
| Data-center specificity | Done: build-time audit; no specific label without the defining term |
| Review-time estimate | Done: [research ledger](../../data/research_ledger.json), about 0.5 to 1 agent-minute per target |

