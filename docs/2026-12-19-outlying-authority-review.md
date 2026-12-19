# Minor Outlying Islands: bounded federal-source review

All nine entries now have a primary-source authority review instead of only the generic Interior Department directory link. This is a review of selected access and permit provisions, not exhaustive ordinance, environmental or project-permit research. Every entry remains partial, with independent review pending.

| Area | Reviewed primary source | Supported scope |
| --- | --- | --- |
| Baker | [FWS refuge page](https://www.fws.gov/locations/baker-island-national-wildlife-refuge) | Public access closed; special-use permit and appropriateness/compatibility conditions. |
| Howland | [FWS refuge page](https://www.fws.gov/locations/howland-island-national-wildlife-refuge) | Public access closed; special-use permit and appropriateness/compatibility conditions. |
| Jarvis | [FWS refuge page](https://www.fws.gov/locations/jarvis-island-national-wildlife-refuge) | Public access closed; special-use permit and appropriateness/compatibility conditions. |
| Johnston | [FWS refuge page](https://www.fws.gov/locations/johnston-atoll-national-wildlife-refuge) | FWS special-use permit plus Air Force approval for land access; the page describes primary Air Force and secondary FWS land jurisdiction. |
| Kingman | [FWS refuge page](https://www.fws.gov/locations/kingman-reef-national-wildlife-refuge) | Public access closed; special-use permit for appropriate activities. |
| Midway | [FWS refuge page](https://www.fws.gov/locations/midway-atoll-national-wildlife-refuge) | Public visitation currently closed; all activities and entry require a permit. Linked monument permitting procedures were not reviewed. |
| Navassa | [FWS refuge page](https://www.fws.gov/locations/navassa-island-national-wildlife-refuge) | Refuge closed to public. This page does not establish a construction-permit procedure. |
| Palmyra | [FWS refuge page](https://www.fws.gov/locations/palmyra-atoll-national-wildlife-refuge) | Special-use permits or specific partnerships; manager-presence, vessel and Nature Conservancy access conditions. No blanket inference that all property is federally owned or all visitation prohibited. |
| Wake | [Official 2025 annual Wake Island Code](https://www.govinfo.gov/content/pkg/CFR-2025-title32-vol6/pdf/CFR-2025-title32-vol6-part935.pdf) | 32 CFR 935.10–.11 delegates civil administration and permit authority; .152 requires island permits for listed profit activities and erection or major alteration of structures. Current amendments remain unverified. |

The eight FWS pages were captured on December 19, 2026 UTC. Selected access, visit, pass-detail and relevant authority-allocation passages were read. The original HTML and its hash are archived; extracted text and exact reviewed anchors are committed in [the page manifest](../data/research/outlying/2026-12-19/pages.json). No linked compatibility determinations, general federal regulations or project registers were exhaustively reviewed.

Wake's 16-page PDF is the **July 1, 2025 annual edition**, not a verified December 2026 current code. Selected PDF pages 2–3 and 15–16 were read, including the relationship with Air Force permits, revocation, structural activities and restricted areas. The current eCFR section was inaccessible through the web research tool. Later amendments, current Air Force instructions and real-property outgrants remain unresolved. [PDF capture manifest](../data/research/outlying/2026-12-19/pdfs.json).

[Structured review](../data/research/outlying/2026-12-19/authority-review.json) records source identity, hashes, reading limits and unresolved scope for every entry. The coverage viewer links directly to these reviewed primary sources. These records do not enter adopted numeric COMPASS features and do not create an empty data-center permit history.

Repeat offline checks with `make research-source-checks`. `lib.outlying.authority_reviews` requires all nine distinct frame IDs, matching source references, byte hashes, agency anchors and the disclosed Wake edition. If ignored raw captures are present, their hashes and sizes are checked too; their absence is not described as a replay of original bytes. `make research-status` incorporates the bounded reviews while retaining each entry's incomplete status. A test deliberately alters a source text and verifies rejection.
