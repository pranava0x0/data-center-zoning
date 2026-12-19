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

The current subset contains ten numeric outputs in seven bundles, with 417 rule/threshold review items.
Each output remains **candidate_requires_independent_review**. The author reviewed selected operative clauses
and exceptions for all ten outputs; source hashes, PDF pages, excerpt hashes and review methods are in
`data/compass_contract/excerpt_reviews.json`. Fairview's scanned clauses were visually transcribed. Aurora's
rooftop chiller rule adds a 1,500-foot alternative to the existing 1,000-foot ground-chiller requirement; the
adapter now selects 1,500 feet and preserves both conditions. An author review is not the independent legal audit.

The unmodified installed **INFRA-COMPASS 0.34.0** data-center plugin's `save_structured_data` finalizer was
actually executed on the seven bundles. It produced ten CSV rows with every candidate value, feature, type,
source URL and source excerpt preserved. The test verifies the installed schema/configuration/entry-point hashes
against the tagged contract. Networking was blocked before processing candidate data; upstream package imports
may first download NLTK corpora. No LLM extraction or hosted COMPASS viewer import was performed.
[Recorded check](../output/research/compass-upstream-smoke.json) ·
[Finalized candidate CSV](../output/compass/upstream-finalized-candidates.csv).

Repeat with Python 3.12 and the pinned upstream installation:

```sh
python3 -m pip install 'git+https://github.com/NatLabRockies/COMPASS.git@28d015c64b5cdcb616a4cd8fcf6fa5433299a08a'
make compass-upstream-smoke COMPASS_PYTHON=/path/to/environment/bin/python OUT=/tmp/atlas-compass-upstream
```

The local run used an isolated temporary conda-forge environment because macOS needed Poppler C++ headers
and pkg-config to compile `pdftotext`. Its exact native package URLs are in
`data/compass_contract/upstream-smoke-conda-osx-arm64.txt`; Python package versions are in
`data/compass_contract/upstream-smoke-requirements.txt`. The macOS ARM native lock is platform-specific.
No shell startup or global package configuration was changed. After a new passing run, copy its `report.json`
to `output/research/compass-upstream-smoke.json` and its `ordinances.csv` to
`output/compass/upstream-finalized-candidates.csv`. Packaging rejects a stale input fingerprint or changed CSV.

Qualitative rules, telecom and permit events retain their separate exports. Independent feature, adoption,
currency and excerpt-completeness review, actual extraction, and hosted viewer ingestion remain separate gates.
The upstream candidate CSV is a software interoperability artifact, not an official NLR release or a legally
approved database. The source-document dates and legal limitations still apply.

Tests verify the pinned schema, reject contract drift, replay exports byte-identically, preserve Fairfax's
separate building and equipment setbacks, and ensure that size triggers and study radii do not become
maximum sizes or setbacks. Browser tests verify deep links, all 56 areas, explicit territory gaps, safe empty
results, map handoff and phone layouts. Download packages include the schema, source manifest and license.
Numeric export also rejects any missing reviewed operative excerpt, including an alternative sharing an output row.

The research status file also retains the separate US Minor Outlying Islands and tribal-government frames. They are outside the 56 state/DC/inhabited-territory entries and have no established exhaustive-research status.
