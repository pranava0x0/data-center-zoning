# COMPASS data-center module check · December 18, 2026

The module is released software, beyond the earlier “in development” description. Release v0.33.0 names
one-shot data-center extraction, and PR 608 was merged November 19, 2026.
[Release](https://github.com/NatLabRockies/COMPASS/releases/tag/v0.33.0) ·
[Merged implementation](https://github.com/NatLabRockies/COMPASS/pull/608).

The tagged entry point constructs a schema-based extractor with technology `data_centers`.
[Tagged entry point](https://github.com/NatLabRockies/COMPASS/blob/v0.33.0/compass/extraction/data_centers/__init__.py).
The schema's version is 2.0.0. It covers siting dimensions, permitted-use districts, pauses, environmental
constraints, equipment, power, cooling, water and definitions. Each output keeps a feature, facility tier,
value, units, locator, summary, verbatim source passage and explanation. For numeric features it selects one
restrictive value per feature/tier, retaining alternatives in the summary.
[Tagged schema](https://github.com/NatLabRockies/COMPASS/blob/v0.33.0/compass/extraction/data_centers/data_centers_schema.json).

The configuration targets enacted local provisions, excludes proposals and superseded text, and retains
conditions when local classes share a tier. These are extraction instructions, not demonstrated accuracy.
[Tagged configuration](https://github.com/NatLabRockies/COMPASS/blob/v0.33.0/compass/extraction/data_centers/plugin_config.yaml).

A public data-center dataset was **not established by this check**. The repository README's dataset section
links other technologies without a data-center entry. The COMPASS website returned no readable dataset
listing to the research tool. Neither observation proves no dataset exists or is announced elsewhere.
[Repository dataset links](https://github.com/NatLabRockies/COMPASS/blob/main/README.rst) ·
[COMPASS website](https://compass.nlr.gov/).

The atlas can offer independently reviewed labels, dated editions and action histories alongside an upstream
extractor. That is an inference about complementary uses. A crosswalk must preserve the atlas's separate
conditional thresholds when upstream combines them into one numeric value and prose alternatives. No
upstream execution, ingest test, dataset comparison or endorsement was performed. The release page displayed
November 21 without a year in the retrieved text; release-year metadata was not independently resolved here.
