# Telecom right-of-way: who controls the road, and what is data-center specific

Direction 5 of the [plan](plans/05-telecom-right-of-way.md).

## Who maintains Virginia's streets

Whose permit governs work in a street depends on who maintains it. A state-maintained road needs VDOT's land use
permit (24VAC30-151); a locality-maintained street needs the locality's own street or excavation permit, plus
VDOT on any state route through it. [`telecom_row_control.py`](../scripts/lib/telecom_row_control.py) assigns
every entry in the 323-entry Virginia roster from two archived Commonwealth Transportation Board resolutions of
June 24, 2025:

- **FY 2026 payments to cities and certain towns** (Va. Code § 33.2-319), Attachment C: one line per paid
  locality. All 38 cities and 47 towns are listed: `locality_maintained`.
- **FY 2026 Arlington and Henrico maintenance payments** (Va. Code § 33.2-366): the two counties that withdrew
  from the secondary system: `county_maintained`.
- VDOT itself: `vdot_agency`.
- Everyone else (93 counties and 142 towns): `vdot_presumed`, with `road_maintenance_evidence = inferred from absence`.
  Absence from the payment lists is an inference, and it is labeled as one.

Results are in [`output/telecom/row_control.csv`](../output/telecom/row_control.csv) and on every row of the
authority table (`road_maintenance*` columns). The parser fails if the resolution text changes or the list stops
resolving to exactly 85 distinct roster localities.

Maintenance is not fee ownership, an easement or a franchise. Private and not-yet-accepted streets (Fairfax's
utility permit covers those), federal roads, railroads and utility easements are outside this finding.

## General, large-load specific or data-center specific

Every telecom requirement carries `scope_class` and a `scope_check` that the collector derives from the text:

- `data_center_specific` or `large_load_specific` must have the defining term in the quote, on the cited page
  (with the term also in `scope_basis`), or within 1,500 characters of the quote. Otherwise the build fails.
- `general` fails if its quote names data centers or large loads.

As of this release, 204 requirements (197 published, 7 held):

| Scope | Count | Records |
|---|---|---|
| General | 198 | State ROW statutes and agency rules (Virginia, Ohio R.C. 4939, 5515, 5547 and 5571, Texas Local Gov't Code ch. 283 and 284), small cell law, local ROW codes, permit pages and forms in 52 Virginia authorities, and in OH and TX. Five are held: Colonial Heights' unsigned Verizon franchise draft and Bluefield's pending Point Broadband franchise (four terms) |
| Data-center specific | 6 | Mesquite Ord. 5259 (two telecom capacity provisions in its data center CUP section), Hanover's two filed data center proffers (held: Mountain Road was reported denied in May 2026; Iron Horse has only a Planning Commission recommendation), Virginia's data center sales tax exemption naming routers and connections, Oregon's pause on data-center ROW and easement requests on state land |
| Large-load specific | 0 | None found |

The finding: right-of-way and fiber rules are general. They regulate the provider and the work, not the
customer. Data-center-specific telecom rules appear in three places only: data center zoning ordinances that
ask the applicant to show telecom capacity (Mesquite), project-specific proffers that list fiber as an accessory
use (Hanover), and state actions aimed at data centers as land users (Oregon) or taxpayers (Virginia). Searches
for a large-load or data-center rule inside a ROW, franchise or dig-once ordinance found none in Virginia, Ohio or
Texas. Texas S.B. 6, the 2025 large-load interconnection law, never mentions rights-of-way, fiber or
telecommunications; large-load law concerns electricity service, not rights-of-way.

`framework_role` separates state law that sets or limits local terms (`state_framework`) from state agency rules,
executive directives, guidance, tax incentives, local rules and project conditions. Local rules list the state
framework rows of their state in `state_framework_ids`.

## Oregon

The Governor's September 8, 2026 announcement directed state agencies to pause unapproved requests for
easements, rights-of-way, leases and land-use permits on state-owned property for data center projects through
July 1, 2027. The announcement is archived; no separate directive text was found. News reports say ODOT then held
fiber-optic right-of-way applications; no ODOT record is archived, so no permit or data-center link is recorded.

## Not done

- Virginia source review: 10 verified, 42 partial, 17 blocked and 254 not reviewed of 323 roster entries. Of the
  88 authorities that maintain their own streets, 49 have a verified or partial review (`street_authorities`).
  Partial means a permit page or form was read, not the full code: Municode, American Legal and eCode360 refused
  automated retrieval for every city and town. Road maintenance is a separate, complete finding.
- Ohio and Texas have 14 and 15 authorities with a verified or partial source review (state statutes, ODOT or
  TxDOT guidance, county and township road law, and the larger data center cities), but no government roster
  denominator yet, so no coverage percentage is stated. American Legal, ecode360 and several city sites refused
  retrieval (Canton, Cleveland's code, Johnstown, Garland and the Dallas, Fort Worth and Houston codes).
- Texas ch. 284's four network node rows were checked against the current code text, rendered in a browser
  because the statutes site needs JavaScript; none of the four sections has been amended since 2017, so they are
  now published. Other ch. 283 and 284 rows still rest on the enrolled bills. TxDOT rests on district guidance, since 43 TAC ch. 21 could not
  be archived.
- No telecom audit scores (direction 1 method).

## Feature dictionary

[`data/telecom/feature_dictionary.json`](../data/telecom/feature_dictionary.json) defines 16 features (permit
required, permit fee, right-of-way use fee, bond, insurance, restoration, depth of cover, traffic control, decision
time, dig once, pole attachment, franchise, notice, small cell limits, state authority framework, and data center
condition). Every requirement gets one feature by a whole-word keyword rule on its title and summary ("fee" does not match
"feet"). A feature name and value reviewed with the record (nine rows, such as the 500-foot connection length)
are kept as written. Otherwise a value, unit and comparator are set only when the quote itself states the number (for example Purcellville's $1.05 per access line
or an 18-inch minimum cover); every other row is `qualitative`. One-time application fees are kept apart from
recurring right-of-way use fees.

## Map

In the telecom view of Virginia, localities that maintain their own streets (cities, and Arlington and Henrico)
have a heavy outline and localities with no source review a dashed one; each locality's tooltip and selected-locality note say who maintains its streets and the review status.

## Accuracy audit

[`data/telecom/audit/`](../data/telecom/audit/) holds a stratified audit of 30 Virginia authorities (seed 20261130;
3 state issuers, 4 counties, 15 cities, 8 towns), one published requirement each, re-checked against the archived
source by a separate agent that did not write the records:

| Check | Pass |
|---|---|
| Quote appears verbatim | 30 of 30 |
| Locator points to the passage | 29 of 30 |
| Summary and brief claim no more than the source | 23 of 30 |
| General vs data-center scope | 30 of 30 |
| Document status | 29 of 30 |

22 of 30 passed every check. The failures were overstated summaries (a "may be required" read as required, a
bid solicitation read as a standing rule, a draft franchise read as guidance), one wrong locator and one wrong
document status. All eight were corrected in this release, and the draft franchise is now held. The weak point is
the prose written around a correct quote, not the quote or the scope label. The sample was drawn before the
last Virginia batch, so those rows are not in it.

## Source text, not publisher pages

The repository commits what the collector reads, not the publisher's files. Each retrieved source has
`data/telecom/text/<id>.json`: the page text for HTML, the text of each page for a PDF, plus the parsed fields and
step timeline for a VDOT application page. [`sources.json`](../data/telecom/sources.json) keeps the SHA-256 and size
of the original bytes (`sha256`, `bytes`) as the provenance receipt, and `text_sha256` for the committed text, which
the collector checks on every replay. The original files stay in the local cache (`cache/telecom/`, not committed);
[`telecom_fetch.py`](../scripts/collectors/virginia/statewide/telecom_fetch.py) writes both.

Committing whole pages had carried the publishers' page code into the public repo, including browser Google Maps
keys in 23 saved city pages, which raised GitHub secret-scanning alerts. The keys belong to those cities and are served
by their live sites, so the alerts were dismissed rather than history rewritten. A test fails if an HTML or PDF file
or a Google API key is committed under `data/telecom`. Replaying from text gives byte-identical telecom outputs.
