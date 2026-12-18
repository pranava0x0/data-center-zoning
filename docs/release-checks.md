# Atlas release checks · 2026-12-18-v2

[Open the standalone atlas](../viewer/index.html) · [Federal records](../viewer/federal.html) · [Local follow-up queue](../output/priority_local_backlog.csv)

| What the atlas counts | Records |
|---|---:|
| Published rules and official permitting requirements | 389 |
| Ordinance candidates withheld from default results | 28 |
| Dated or explicitly undated project history records | 14,479 |
| Distinct permit keys | 5,654 (245 active, 1,895 historical, 3,514 current status unconfirmed) |
| Federal records already included in history | 2,034 |
| Distinct federal permit keys already included above | 45 |
| Published fiber/telecom requirements (separate collection) | 531 |
| Held fiber/telecom research | 17 |
| Telecom instruments / applications | 35 |
| Telecom dated actions | 60 |
| Saved checksums recomputed from local files | 1,093 of 1,093 |

The [COMPASS cross-check](../output/compass_crosscheck.json) reconciles 34,466 feature rows across five upstream releases. No history, facility or agency-action count should be read as the number of active data centers. [How a row is cited](evidence-receipts.md).

**Telecom coverage.** Virginia source checks are 10/323 (3.1%) against the pinned 2022 government/VDOT baseline. The original pilot is 3/4 (75.0%). These are source-review measures, not ordinance or history completeness. Leesburg charter review is partial; permit-process access remains blocked. Data-center history is through 2026-11-15; the telecom baseline snapshot is 2026-11-21, with later additions carrying individual source-capture dates. Source currency varies. [Virginia authority follow-up queue](../output/telecom/authority_coverage.csv).

**Geographic limits.** The first pass reconciled 72,418 geographic entries and 91,811 government units across 50 states, DC and the five inhabited territories. Some are overlapping geographies, statistical places or special districts. 102 leading county, city or township entries have no matched action in our reviewed local registers. [State-by-state counts](national-progress.md) distinguish local provisions, statewide requirements and federal records.

**Browser results.** 5,753 passing assertions. Cold-open measurements are from local Chrome on the test machine, not cellular or production-network benchmarks. The single-file download was 2.99 MB. Tests also opened an isolated copy without its neighboring files.

| Viewport | Cold open | Filter change | Local history |
|---|---:|---:|---:|
| desktop | 285 ms | 18 ms | 616 ms |
| tablet | 275 ms | 19 ms | 601 ms |
| phone | 237 ms | 16 ms | 517 ms |
| small-phone | 234 ms | 17 ms | 534 ms |

| Task | Maximum actions / swipes / navigations across measured viewports |
|---|---:|
| Read first rule | 0 / 0 / 0 |
| Find the Botetourt zoning rule | 2 / 0 / 0 |
| Read cited evidence | 1 / 0 / 0 |
| Open the government source | 1 / 0 / 1 |
| Switch to local permit history | 1 / 0 / 0 |

**Independent accuracy audit.** Frozen sample: 150 entries; pending: 150. Source checks and accuracy measurements are separate. [Audit page](../viewer/accuracy.html) · [Review protocol](accuracy-audit.md).

**Exhaustive research.** 0/56 areas established exhaustive. Geographic presence and cached replay do not close local ordinance or permit research. [National reconciliation](../output/research/national-status.json) · [Territory source pass](2026-12-18-territory-telecom-review.md).

**COMPASS interchange.** 10 numeric candidate outputs validate against the pinned v0.34.0 schema. Independent semantic/full-excerpt review and actual upstream ingestion remain unproven. [Contract and limitations](compass-interchange.md) · [Comparison viewer](../viewer/explorer.html).

**Snapshot repeatability.** An isolated working-tree copy without the ignored evidence cache, with Python network connections blocked, rebuilt a byte-identical release ZIP. [Recorded result](../output/research/snapshot-replay.json) · [Repeat script](../scripts/review/snapshot_replay.py). This checks packaging rather than exhaustive research.

**Companion model review.** Three noise-engine integration checks fail at the reviewed companion revision. Its uncited presets remain outside legal-feature exports. [Review findings](2026-12-18-antigravity-noise-review.md) · [Recorded checks](../output/research/companion-noise-review.json).

[All browser journeys and measured interaction budgets](../output/uat.json) · [Repeat the build](../Makefile) · [Token and storage estimates](scale.md).
