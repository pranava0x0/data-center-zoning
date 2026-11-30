# Ordinance depth and change tracking

Direction 3 of the [plan](plans/03-ordinance-depth-and-change-tracking.md). The ordinance table answers "what does
this jurisdiction's data center rule say". This layer adds where coverage is measured, which edition a rule
comes from, how moratoria start and end, and what happens when a pinned source changes.

## Coverage denominator

[`data/ordinance/targets.csv`](../data/ordinance/targets.csv) is frozen with a cutoff date (2026-11-29) by
[`ordinance_targets.py --freeze`](../scripts/pipeline/ordinance_targets.py); the build never rewrites it.

- Per layer (county, incorporated place, governing township), the smallest set of jurisdictions holding 80
  percent of that layer's PNNL facility markers, plus every locality in the
  [local follow-up queue](../output/priority_local_backlog.csv): 272 targets.
- Statistical places are excluded because they do not legislate. Their markers are still in the county layer.
- A new denominator needs a new cutoff and a reviewed diff; `--freeze` refuses to overwrite.

[`output/ordinance/target_coverage.csv`](../output/ordinance/target_coverage.csv) gives every target one status:

| Status | Meaning |
|---|---|
| `pathway_table` | At least one published data-center rule with coded zoning pathways |
| `partial` | Published data-center rules, but no coded pathway |
| `no_dc_provision_found` | The code was read and has no provision naming data centers. Not a finding that data centers are allowed or banned |
| `no_zoning_authority` | The government has no general zoning power (most Texas counties) |
| `blocked` | The code publisher refused retrieval |
| `pending_only` | Only drafts or hearings were found |
| `not_reviewed` | No recorded review |

Coverage is always stated as "N of M target jurisdictions" ([summary](../output/ordinance/summary.json)), never as
a row count. Only rules labeled data-center specific or high-energy facility count; a general stormwater or
building rule does not make a jurisdiction covered.

## Data-center specificity

[`scope_audit.py`](../scripts/pipeline/scope_audit.py) checks every published row labeled data-center specific
against its archived source. It looks for the defining term (data center, data processing or storage facility,
server farm, hyperscale and similar) in the quote, then within 1,500 characters of any occurrence of the quote,
then on the cited page of a scanned document. A specific label whose archived instrument never names the use
fails the build. A general row that quotes a data-center term is reported for review. Results:
[`output/scope_audit.json`](../output/scope_audit.json).

Short quotes such as a table heading can occur many times in a code. `repeated_quotes` lists them: for those
rows the locator, not the quote alone, identifies the passage.

## Pathways

[`data/pathways.csv`](../data/pathways.csv) has a `trigger` column: the size, load or area threshold that sends
an application down that path. Fifteen rows were backfilled from the same rule's reviewed trigger or threshold
fields; the rest are blank (not recorded). The path vocabulary is checked, and adds `silent`: the full use table
and legend were read and the district does not list the use. `silent` is never inferred from a search miss.

The [pathway drift check](../scripts/pipeline/check_pathway_links.py) still fails on any unreviewed change. A
reviewed change is accepted with `--accept RULE_ID ... --reason "..."`, which writes
[`data/pathway_review_log.json`](../data/pathway_review_log.json). An empty trigger is not fingerprinted, so
adding the column did not reopen rows that have none.

## Editions

[`output/ordinance/editions.csv`](../output/ordinance/editions.csv) has, for every rule: `adopted`, `effective`,
`expires`, `ordinance_no` and `supersedes`, each with a `_basis` column. A value comes from the reviewed research
row, the moratorium register (expiry), the locator (ordinance number only, labeled "parsed from locator"), or the
edition register [`data/ordinance/editions.json`](../data/ordinance/editions.json). Anything else is the literal
`unknown`; no blank is exported. Research rows themselves are not edited, so their review pins stay valid.

## Moratorium register

[`data/ordinance/moratoria.json`](../data/ordinance/moratoria.json) holds one measure per moratorium and one
action per adoption, extension, amendment, expiry, repeal or replacement. Each action carries a 25-word-or-less
quote that must match the archived text of its source; an action whose quote does not match is kept and marked
held. Each action also states `instrument_status`: `signed or recorded`, `adoption reported by issuer` (a
government news page or staff report), or `proposed or unsigned`. A matched quote from a draft is held too: it
shows what was proposed, not what was adopted. A measure's start is its verified adoption date, its end the latest verified stated end, or
`open as of <date>`. `dc_specific` records whether the instrument names data centers, or covers them within a
broader class (`broader`), for example a pause on all telecommunications and data storage facilities.

## Source changes

When a rule's archived source bytes differ from the pinned bytes, the build holds the row as
`changed_since_review`, or as `passage_not_matched` when the refresh removed the quoted passage. [`output/ordinance/review_queue.json`](../output/ordinance/review_queue.json) now adds a
review item with both hashes, whether the quote survives, and a sentence-level diff of the passage around it.
Reviewing that diff and re-pinning is a separate, logged decision.

## Pending changes and manual capture

- [`data/ordinance/pending.json`](../data/ordinance/pending.json): drafts, hearings and agenda items that could
  change a provision. Each needs a source and an unadopted stage; the build rejects one marked adopted. Pending
  items never enter the rule table.
- [`manual_capture.py`](../scripts/ordinances/discovery/manual_capture.py) registers a page a person saved by
  hand (publishers that return 403 to scripts). The file is hashed and cached like any fetch, and the index records
  `capture_method` and `captured_by`. A capture shows what the page said when saved, not that it is in force.

## Cross-reference: Data Center Policy Tracker

[`data/ordinance/tracker_moratoria.json`](../data/ordinance/tracker_moratoria.json) is a pinned snapshot (with its
SHA-256 and generation time) of the moratorium records in the companion
[Data Center Policy Tracker](https://pranava0x0.github.io/datacenterpolicytracker/#moratoriums). It is a quick
reference and lead list, not evidence:

- Each register measure is matched by state, jurisdiction kind (state, county, township, municipality) and name.
  Matched measures and their ordinance rules carry deep links such as
  `https://pranava0x0.github.io/datacenterpolicytracker/#moratorium/<id>`, shown on rule cards and the moratorium
  page.
- `tracker_date_check` compares the register's verified start with the tracker's enacted date. A difference is
  shown for review and never overwrites the register.
- Enacted tracker moratoria with no register entry are exported as
  [`tracker_moratorium_leads.csv`](../output/ordinance/tracker_moratorium_leads.csv), with a flag for those in the
  target list. They are the next research queue.

## Viewing changes

- The ordinance view has an "Adopted or effective since" filter. Most rules have neither date recorded, so the
  filter shows only rules that do.
- The static moratorium page (`moratoria.html` in the published site) has the dated timeline, the policy-tracker
  column, source changes awaiting review (both retrieval dates and the passage diff), and the most recently
  adopted or effective rules.

## Research cost

[`data/research_ledger.json`](../data/research_ledger.json) records each research batch's agent tokens, tool calls
and minutes, and the targets, authorities or measures it dispositioned. Reaching a disposition took about 0.3 to 1.0
agent-minutes and 6,000 to 12,000 tokens per unit, before integrating review. Most of the remaining cost is
publisher blocking, not reading.
