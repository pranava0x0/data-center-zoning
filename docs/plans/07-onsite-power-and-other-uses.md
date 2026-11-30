# Direction 7 · On-site power and neighboring uses

Large data centers increasingly propose their own generation and storage. Local codes written for a warehouse
with servers do not say how they treat a gas turbine, a battery yard or a small reactor on the same parcel.
This direction records how local codes classify those uses.

## Where it stands

- The atlas has three rows scoped `high_energy_facility` and no rows for batteries, on-site gas generation or
  nuclear.
- NLR publishes wind, solar, geothermal and transmission ordinance data. Its code has modules for gas plants,
  gas pipelines and oil and gas wells with no national dataset identified. NLR has no public battery-storage
  layer; one report describes a manual Texas battery search that found three municipal requirements.
- The schema note "an on-site emergency generator is not automatically a utility power plant" is the only
  treatment of the question.

## What to build

1. **A use-classification table.** For each target jurisdiction, how the code classifies each of the
   following, and by which pathway: emergency backup generators, prime or continuous on-site generation,
   battery energy storage, a private substation, fuel storage, and a nuclear reactor. Values: accessory to the
   principal use, separate principal use, utility use, not addressed, prohibited.
2. **Battery storage provisions** as a first new technology: setbacks, fire-code edition adopted, emergency
   response plan, decommissioning and financial assurance, moratoria. This is the gap NLR has not filled.
3. **On-site gas generation**: local use classification, noise and stack-height rules, and the pointer to the
   state air permit layer from direction 6.
4. **Nuclear at local level**: what local zoning says, and the limit of what it can say given federal
   authority over radiological safety. Record state siting-board rules and any local resolution of support or
   opposition as separate record types.
5. **Cryptocurrency mining** as a distinguished use. Many "high energy use" ordinances were written for it and
   are applied to data centers. Record which the text names.
6. **A collector profile per technology**, reusing discovery terms, dictionaries and the audit method.

## Steps

1. Add the classification table for the Virginia targets first; the reading is already largely done.
2. Write the battery feature dictionary and collect for the twenty jurisdictions with the most facilities.
3. Add discovery term sets per technology in `scripts/lib/terms.py`; measure discovery against a hand-built
   positive panel before trusting it.
4. Add a `technology` column to the rule export, as the telecom export already has.
5. Add a technology switch to the viewer; counts never mix technologies.

## Done when

- Every target jurisdiction has a classification row for each of the six uses, including "not addressed".
- Battery provisions for twenty jurisdictions are published with audit scores.
- No count in the viewer sums across technologies.

## Risks

- **Silence is the common answer.** Most codes will not address these uses. "Not addressed" is a finding about
  the text, not a finding that the use is allowed.
- **Federal and state authority limits local nuclear rules.** State what the local text says and do not
  characterize its enforceability.
- **Fire codes are adopted by reference.** The local rule may be one line adopting an edition. Record the
  edition and the adopting section.
- **Overlap with NLR.** Do not rebuild wind, solar, geothermal or transmission. Link to NLR's features for the
  same jurisdiction.

## Depends on

Direction 2 for the dictionary pattern, direction 3 for the target list, direction 6 for state air and
siting-board layers.
