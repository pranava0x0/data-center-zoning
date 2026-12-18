# COMPASS interchange and comparison viewer

The [comparison viewer](../viewer/explorer.html) uses the live COMPASS viewer's observed workflow: a
configuration panel, collection and spatial-resolution controls, a shareable configuration, a legend-like
area summary and downloadable filtered records. It links into the existing atlas map rather than asserting
that its feature counts are a new geographic permission layer. It runs locally and has no map-service dependency.
The reference viewer was inspected at [COMPASS](https://compass.nlr.gov/data-viewer/map-configuration).

The latest release visible during this check was
[v0.34.0](https://github.com/NatLabRockies/COMPASS/releases/tag/v0.34.0). The exact tagged data-center schema,
configuration, entry point and upstream BSD license are saved under `data/compass_contract/`, with URLs and
SHA-256 hashes in its manifest. The tagged schema is version 2.0.0. The adapter validates actual payloads
against that schema using the established `jsonschema` library; it does not substitute an invented validator.
[Upstream contract](https://github.com/NatLabRockies/COMPASS/blob/v0.34.0/compass/extraction/data_centers/data_centers_schema.json).

Run `make compass-interchange`, or build the whole package with `make site`. The JSON contains one bundle
per issuing local authority and source document. `payload` has the upstream fields; `sidecars` preserve rule
IDs, provenance, comparators, all coded alternatives and review flags. No atlas fields are injected into the
strict upstream payload. Numeric selections use an explicit metric crosswalk and preserve alternatives.
GFA triggers, sound-study radii, general permits, state provisions and unmapped concepts stay out of the
local-data-center subset. No new facility tier is inferred from a size threshold.

The initial subset contains ten numeric outputs in seven bundles, with 415 rule/threshold review items.
Each output is **candidate_requires_independent_review**. Atlas quotes can be shorter than the complete
passage requested upstream; structural validity is not semantic approval. Qualitative rules, telecom and
permit events are not silently forced into this data-center-only contract. Their existing exports remain
separate. A hosted COMPASS viewer import or execution of the full upstream extraction pipeline has not
been demonstrated. An independent feature/excerpt review and an actual upstream ingestion test are the
remaining interoperability gates.

Tests verify the pinned schema, reject contract drift, replay exports byte-identically, preserve Fairfax's
separate building and equipment setbacks, and ensure that size triggers and study radii do not become
maximum sizes or setbacks. Browser tests verify deep links, all 56 areas, explicit territory gaps, safe empty
results, map handoff and phone layouts. Download packages include the schema, source manifest and license.

The research status file also retains the separate US Minor Outlying Islands and tribal-government frames. They are outside the 56 state/DC/inhabited-territory entries and have no established exhaustive-research status.
