# Direction 2 · A release other tools can load

Publish the data-center and telecom collections in the shape NLR's COMPASS releases use, so a reader who
already works with the wind, solar or transmission workbooks can join this one without a custom parser.

## Where it stands

- [published.csv](../../output/published.csv) is one row per reviewed provision. Thresholds sit in JSON; 73 of
  312 rows have a structured threshold. COMPASS publishes one row per **feature** with `Value`, `Units` and
  `Summary` columns.
- Eight published rows have no mapped GEOID.
- The searched-jurisdiction file exists ([coverage.csv](../../output/coverage.csv)) but is not packaged as a
  release companion.
- The telecom export already carries `feature`, `value`, `units` and `comparator`, but 35 of 42 rows leave the
  feature blank.
- No feature dictionary exists for either technology.
- The [November 17 audit](../2026-11-17-post-claude-compass-audit.md) lists this as acceptance item 3. Nothing
  has been round-tripped through an NLR tool, and no NLR endorsement exists.

## What to build

1. **A data-center feature dictionary**, `data/dictionary/data_center_features.csv`: feature name, definition,
   allowed units, comparator rules, and what the feature must not be confused with. Seed it from the published
   NLR taxonomy of common data-center ordinance elements and from the 312 rows already reviewed. Expected
   families: use pathway by district, size and load triggers, setbacks by receptor, height, noise (limit,
   measurement point, period, generator testing), screening, water supply, wastewater, backup generation,
   decommissioning, moratorium, required studies, utility verification.
2. **A telecom feature dictionary** for occupancy and encroachment, excavation and restoration, traffic
   control, pole and conduit access, easement, franchise, small-cell shot clocks and fees. Do not borrow the
   electric meaning of "franchise" from the transmission release.
3. **Five linked tables per technology**:
   - `features.csv`: State, County, Subdivision, Jurisdiction Type, FIPS, Feature, Value, Units, Summary,
     Section, Ordinance Year, Source URL, plus the sidecar keys below;
   - `searched_jurisdictions.csv`: every jurisdiction attempted, with outcome;
   - `instruments.csv`, `events.csv`, `instrument_locations.csv` for permit history.
4. **Sidecar columns** COMPASS lacks and this project should keep: `rule_id`, `comparator`, `scope_class`,
   `document_status`, exact adoption, effective and expiry dates, verbatim quote, source SHA-256, retrieval
   date, and the decision-maker ladder from direction 1.
5. **A release manifest**: version, cutoff date, row counts, file hashes, the COMPASS workbook edition the
   columns were checked against, and a field-level crosswalk.
6. **An archived, citable release** with a DOI and a CC BY 4.0 notice for the data.

## Steps

1. Draft both dictionaries. Have a second reviewer map 30 existing rows to features and compare.
2. Write `scripts/pipeline/export_features.py`. One provision can emit several feature rows; each keeps its
   `rule_id`. Fairfax residential setbacks are the test case: 200 feet for buildings and 300 feet for
   equipment become two rows, with the intervening-building alternative kept in the summary.
3. Resolve the eight unmapped GEOIDs or mark them state-level or non-geographic explicitly.
4. Fill the blank telecom features or mark the row qualitative.
5. Write `scripts/pipeline/validate_release.py`: string FIPS with leading zeros, nullability, unit and
   comparator against the dictionary, every feature linked to a rule, every rule to a pinned source.
6. Round-trip one Fairfax rule and one VDOT instrument with several dated events.
7. Publish to the downloads page and archive the bundle.

## Done when

- Both dictionaries are committed and every published feature row validates against them.
- Card, CSV and map counts reconcile for the same filter.
- Guidance, applications and individual decisions are in extension tables, not in the enacted-feature table.
- The bundle loads with the same reader code that loads an NLR workbook's "All Ordinances" sheet.

## Risks

- **Numbers without their comparator mislead.** A solar "Roads 1.1" is a height multiplier, not feet. Refuse to
  export a value with no unit and comparator.
- **Gross floor area is not IT load**, and a disturbance threshold is not a campus cap. The dictionary must
  name these pairs.
- **NLR lists a data-center module as in development.** If it ships, publish a crosswalk to it within one
  release instead of competing on column names.

## Depends on

Direction 1 for the decision-maker ladder. Direction 3 supplies more rows; this direction should ship a small
valid release first and grow.
