# Independent accuracy audit

The [public audit page](../viewer/accuracy.html) separates source reproducibility from measured accuracy.
The first frozen draw contains 150 entries from 75,638 frame entries in 42 strata. All reviews are pending;
no accuracy estimate has been established. Existing telecom validation remains a separate collection.

## Reproduce and review

Run `make audit` to validate the labels and regenerate `output/audit/2026-12-18.json`.
Run `make audit-uat` for the audit-page browser checks at four viewport sizes.
`make site` also validates the worksheet and packages the draw, labels, adjudications and scores in the
checksummed release (`2026-12-18-v3`, schema `1.2.0`). Invalid completed labels stop publication.

The draw uses SHA-256 ranking with seed 20261218 and equal round-robin allocation across nonempty strata.
Each stratum receives at least one entry; small strata can be censuses. Input file hashes, marker cutoffs,
frame sizes and inclusion counts are saved in `data/audit/2026-12-18/draw.json`. Missing special-district
identifiers use a deterministic state/name hash. Active county, incorporated-place and township geographies
form the geographic panel. Special districts and tribal governments are separate roster panels. They can
cover the same land; a roster entry does not establish zoning authority. Statewide provisions and statistical
geographies are outside this draw. Unmapped markers mean unknown; bands use the mapped positive-marker
tercile cutoffs, with ties retained in the lower band.

To create a later draw, use a new directory; existing directories cannot be overwritten:

```sh
python3 scripts/pipeline/audit_sample.py --out data/audit/NEW-DRAW --size 150 --seed 20261218
```

Freeze and commit the draw before review. Give the searcher only `labels.json` and this protocol. The
worksheet omits coverage outcomes and marker strata. Keep `draw.json` and the atlas closed until the search
is recorded. A different model family from the collectors should search; a person should adjudicate a
subsample. Record actual identities and independence honestly. An independence checkbox is an attestation,
not an independently verified credential.

1. Independently find the official controlling documents, edition and amendments, including supersession.
   Respect publisher access restrictions. Record the search date (`YYYY-MM-DD`), elapsed minutes, search
   notes and reviewer identity/model family. Do not infer a no-rule finding from a blocked publisher.
2. Record each document as `{url, edition, locator}` and each provision as
   `{document_url, locator, quote}`. Preserve district, exceptions, comparator, value, unit and dates.
3. Then compare with the atlas. Set `discovery` to true or false for whether it found the controlling
   document. `fields` and `currency` are lists of `{key, expected, observed}` comparisons. Use keys including
   the provision ID and field (for example `section-4:setback_ft`). `expected` is the independent label;
   `observed` is the atlas value. Types and units must match. Missing atlas values can be null and disagree;
   unknown hand labels cannot be scored. Never use empty strings to represent unknown labels.
4. Use outcome `reviewed` only after comparison and completion of all three measures. Record comparison
   notes explaining scope and mismatches. Use `blocked` or `no_applicable_document` for those outcomes and
   leave all three measures null. Keep unfinished searches `pending`. A complete review must have a positive
   finite duration and `independent_search: true`.
5. For a disagreement requiring adjudication, add `{id, sample_id, adjudicator, date, reason, decision}` to
   `adjudications.json`, link its ID from the label's `adjudication`, and correct the worksheet explicitly.
   Preserve the original disagreement and the decision in the log. The scorer never invents adjudications.

## What the scores mean

Discovery counts reviewed jurisdictions with an applicable controlling document. Fields and currency count
explicit comparisons, which can be clustered within one jurisdiction. Each score shows its numerator,
denominator and a descriptive 95% Wilson interval, plus stratum breakdowns. Zero denominators produce
`null` and “Not measured,” never 0%.

Equal allocation creates unequal selection probabilities. Pooled scores describe the reviewed sample only;
they are not national precision or recall. Wilson intervals do not adjust for clustering or the sampling
design. Blocked searches and apparent negatives remain visible as outcomes. They cannot establish absence
or enter positive-document discovery recall. A weighted national estimate needs a separate analysis and
an adequate completed sample. This workflow implements the audit infrastructure in direction 1; it does
not satisfy its independent-review or decision-maker-evidence acceptance checks.

The original geographic-check snapshot is retained under `data/audit/2026-12-18/frame/` because upstream research added Washoe County after this draw was frozen. Replay tests use that pinned input; they do not redraw the sample after seeing it.

The v3 additions do not redraw or relabel the frozen sample. Its saved inputs and fingerprints remain the original audit frame. No result has been scored as accurate merely because the release software passed.
