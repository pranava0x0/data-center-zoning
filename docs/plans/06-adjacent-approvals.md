# Direction 6 · The approvals zoning does not decide

A data center that clears zoning still needs water, wastewater, air, power and sometimes federal approvals,
each from a different body. The atlas already holds scattered rows for these. This direction makes each a
complete, separately counted layer and adds the state rules that sit above local zoning.

## Where it stands

- Published rules by category: water and wastewater 32, air and power 21, construction and land 60, building
  and life safety 17.
- History rows include 5,489 air construction permits (4,635 from Iowa alone), 671 construction stormwater,
  412 wastewater and discharge, 262 wetlands and 1,717 airspace reviews.
- Federal history is 2,034 events and 45 distinct permits.
- No layer exists for electric service: large-load tariffs, interconnection queues, substation and
  transmission approvals.
- No layer exists for state preemption, state siting boards, or state tax incentives.
- Six rows concern utility capacity; none is tied to a tariff.

## What to build

Each layer keeps its own issuing authority, its own unit of count and its own coverage statement. None is
summed with another.

1. **Water supply and wastewater.** Withdrawal registration and permits, reclaimed-water allocations,
   industrial pretreatment permits, discharge permits. Record the trigger (capability versus actual use,
   average versus peak), the provider, and whether the provider is the zoning government. Add service-area
   boundaries where the provider publishes them.
2. **Air and backup generation.** State minor-source and general permits for emergency engines, runtime limits,
   testing-hour rules, and nonattainment status of the county. Extend beyond the states whose registers were
   easy to read; Iowa's volume reflects register access, not activity.
3. **Electric service.** For each utility serving a target jurisdiction: the large-load tariff or contract
   terms (minimum demand, contract length, collateral, exit fees, minimum take), the docket and its status,
   and any load-study or queue rule. Join to jurisdictions through utility service territory, with the
   territory source and date.
4. **Transmission and substations.** State certificates, local approvals for substations, and the published
   NLR transmission ordinance features for the same jurisdictions, cited as NLR's data and not restated as
   data-center law.
5. **State law above local zoning.** One row per state provision: siting-board jurisdiction, preemption or
   limits on local authority, required local findings, statewide moratorium or study bills, and sales or
   property tax incentives with their sunset and conditions. Track enacted law and pending bills separately.
6. **Federal.** Keep the current registers; add the federal permitting-dashboard timetable for covered
   projects and environmental-review documents where a federal action exists. A consultation is not a permit.
7. **A per-jurisdiction approvals matrix** in the viewer: rows are approval types, columns are who decides,
   what triggers it, what the atlas holds, and what it has not read.

## Steps

1. Write an authority frame for each layer per state, as was done for Virginia right-of-way: who issues, where
   the register is, what it does and does not publish.
2. Start with the five states that have the most facilities and the weakest non-zoning coverage.
3. Add `data/utility/tariffs.json` and `data/utility/territories.csv`; cite every tariff sheet and docket.
4. Add `data/state_law/` with one file per state, enacted and pending kept apart.
5. Add collectors for state air and water registers using the existing collector layout.
6. Build the approvals matrix from the layers; show "not read" where a layer has no coverage.

## Done when

- Each layer states its denominator: registers read out of registers identified.
- The matrix renders for every target jurisdiction, with gaps shown as gaps.
- Every tariff term cites a filed sheet or order with a page.
- State law rows carry enactment and effective dates and a status.

## Risks

- **Units.** Total facility megawatts, IT load and utility request are different numbers. Gallons per day of
  capability and of use are different triggers. The schema already separates them; keep it that way.
- **A tariff is not a permit**, and a tax incentive is not zoning. Keep document types distinguishable.
- **Service territories overlap governments.** A water provider can serve several; a county can have several
  utilities. Never inherit a rule by containment.
- **Scope creep.** This direction can absorb unlimited effort. Bound each layer to the target jurisdictions
  from direction 3.

## Depends on

Direction 3 for the target list. Feeds directions 8 and 9.
