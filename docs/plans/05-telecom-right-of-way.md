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

## Status, 2026-11-29

Built in part; see [telecom-row-control.md](../telecom-row-control.md).

- Road control: done for all 323 Virginia roster entries from the FY 2026 CTB maintenance resolutions; 235
  entries rest on absence from those lists and are labeled as inferred.
- Source review: Virginia 44 authorities verified or partial (was 10), 41 of the 88 street-maintaining
  authorities. Ohio 14 and Texas 15 authorities verified or partial, above the ten-authority target, but with no
  roster denominator yet.
- State framework rows are tagged `framework_role` and linked from local rules.
- Scope: 174 published requirements are general and 6 are data-center specific (Mesquite, Hanover proffers held,
  Virginia's sales tax exemption, Oregon's state-land pause). No large-load-specific ROW rule was found.
- Not done: the six held rows, feature values for qualitative rows, the stratified telecom audit, and the map
  colored by road controller. Most city codes need manual capture because code publishers refuse retrieval.
