# Direction 5 · Finish the telecom right-of-way collection

Fiber is a siting input for a data center and a permitting burden for a road owner. No national dataset of
local right-of-way rules exists in the COMPASS family. The Virginia pilot proves the record shapes; it does not
yet cover Virginia.

## Where it stands

- 48 requirements: 42 published and 6 held. Thirty-six published rows are Virginia, four Ohio, two Texas.
- 35 instruments and 60 dated actions.
- Source review covers 9 of 323 entries in the Virginia roster (a pinned 2022 government list plus VDOT), with
  one partial.
- Right-of-way control is "not established by government roster" for 322 of 323 entries.
- Leesburg's permit-process page is blocked. Hanover proffers lack adoption evidence. Four Texas enrolled-law
  rows await amendment review.
- 35 of 42 published rows have no feature value.
- Per-batch cost, review time and discovery recall for telecom are unmeasured.

## What to build

1. **Who controls the road.** For each Virginia locality, record whether streets are in the state secondary
   system, city-maintained or town-maintained, with the source and its date. This decides which authority's
   permit applies and is the largest gap.
2. **Complete Virginia source review**: all cities, the towns that maintain their own streets, the counties
   that withdrew from the state secondary system, and VDOT's land-use permit rules.
3. **The feature dictionary from direction 2** applied to every row: permit type, fee, bond, restoration
   standard, depth of cover, traffic control, decision time, dig-once or joint-trench rules, pole attachment,
   small-cell limits.
4. **State framework rows**: the statutes that cap fees, set shot clocks or limit local authority, kept apart
   from local rules and linked to them.
5. **Ohio and Texas transfer** under their own road owners (Ohio municipal home rule and ODOT; Texas cities,
   counties and TxDOT), as a test that the schema is not Virginia-shaped.
6. **Data-center relationship stays explicit.** An instrument is linked to a data center only by a cited
   statement. Route proximity is not a link.
7. **Cost and recall measurement** for telecom, using the method from direction 1.

## Steps

1. Build `data/telecom/row_control.csv` from VDOT's maintenance lists and each locality's code.
2. Work the 323-entry queue in order of facility markers; record source review for each.
3. Resolve the six held rows or record why they stay held.
4. Fill the feature column for the 35 blank rows or mark them qualitative.
5. Add state framework rows for Virginia, Ohio and Texas.
6. Run the stratified audit on 30 Virginia authorities.
7. Extend the telecom map to color by road controller and by source-review status.

## Done when

- Every Virginia roster entry has a road-control finding or an explicit not-established with the reason.
- Source review reaches all Virginia cities and street-maintaining towns.
- Ohio and Texas each have a reviewed authority frame and at least ten authorities.
- Telecom audit scores are published.

## Risks

- **A permit to work in a road is not a franchise, an easement or ownership.** Keep them as separate record
  types.
- **Pending is not denied.** A pending VDOT application says nothing about issuance.
- **County location is not county authorship.** A state permit issued inside a county belongs to the state
  agency.
- **Federal limits change.** FCC small-cell and shot-clock rules bound what a locality can require. Record the
  federal rule's date with any row that depends on it.

## Depends on

Direction 2 for the dictionary. Direction 1 for the audit method.

## Status, 2026-11-30: every item checked

Method in [telecom-row-control.md](../telecom-row-control.md).

| Plan item | Status |
|---|---|
| Who controls the road | Done for all 323 Virginia entries (85 cities and towns and 2 counties named; 235 presumed VDOT, labeled inferred) |
| Complete Virginia source review | Partial: 52 authorities verified or partial (was 10); 49 of the 88 street-maintaining authorities; 17 blocked by publishers |
| Feature dictionary on every row | Done: 16 features; values only where the quote states a number, the rest marked qualitative |
| State framework rows | Done for Virginia, Ohio and Texas, tagged `framework_role` and linked from local rules |
| Ohio and Texas transfer | Done: 14 and 15 authorities reviewed (target was 10); no roster denominator yet |
| Data-center relationship explicit | Done: scope check against the text; 6 data-center specific, 0 large-load specific, 198 general |
| Cost and recall measurement | Cost done ([research ledger](../../data/research_ledger.json)); recall not measured (needs a known-positive list) |
| Resolve the held rows | Done: 4 Texas rows published after a current-code check; Hanover proffers stay held with reasons; 5 new drafts held |
| Stratified audit of 30 Virginia authorities | Done: quotes 100%, scope 100%, locators and status 96.7%, claims 76.7%; all failures corrected |
| Map colored by road controller | Done: heavy outline for street-maintaining localities, plus tooltip and selected-locality note |
| Map colored by source-review status | Done: dashed outline for unreviewed Virginia localities; status in each tooltip |

