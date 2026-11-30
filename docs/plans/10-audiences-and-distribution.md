# Direction 10 · Get it to the people who would use it

The atlas is a static viewer and a set of CSVs. Each audience below needs a different way in.

## Who benefits, and what each needs

| Audience | Question they bring | What serves them |
|---|---|---|
| County and city planners drafting an ordinance | What have comparable places adopted, with what numbers? | Provision grid, numeric distributions, clause library with citations |
| Elected officials and their staff | What did neighbors do, and what happened next? | One-page jurisdiction brief, moratorium outcomes |
| State legislators and agency staff | Where do local rules vary, and where does state law already reach? | State preemption matrix, state summary |
| Community groups and residents | What governs the project near me, and who decides when? | Point lookup, case timeline, hearing dates, plain-language cards |
| Site selection and development teams | Where is the pathway by right, and how long does discretionary approval take? | Pathway table, time-to-decision, approvals matrix |
| Utilities and grid planners | Which local rules gate the load in my territory? | Territory join, moratorium register |
| Fiber and telecom providers | Who controls the road, and what does the permit require? | Right-of-way collection |
| Economic development offices | How does our process compare? | Peer comparison |
| Journalists | What changed this month, and what is the count? | Change feed, citable counts with denominators |
| Researchers | Can I join this to my data? | Versioned release with DOI, dictionary, audit scores |
| National labs and federal programs | Does this extend existing ordinance data? | Interoperable release, validation labels |
| Attorneys and consultants | Where is the adopted text and the edition? | Pinned sources, redlines, locators |

## What to build

1. **Jurisdiction briefs.** One generated page per target jurisdiction: pathway by district, numeric
   standards, moratorium status, recent cases and decisions, the approvals matrix, and what the atlas has not
   read. Printable. Every sentence traces to a row.
2. **State summaries**, in the same form, with the state-law layer.
3. **A change feed.** Per release: new provisions, amended provisions with diffs, moratoria adopted, extended
   or ended, decisions. As a page, RSS, and CSV.
4. **A query interface for programs.** A read-only API or tool server over the release, where every answer
   carries a provenance envelope: sources, retrieval dates, and what was not covered. An empty result says
   whether the jurisdiction was searched.
5. **A clause library for drafters.** Adopted clauses by topic, each with its jurisdiction, date and citation.
   Labeled as examples of adopted text, not recommended language.
6. **A peer-comparison view**: pick a jurisdiction, see the same fields for chosen peers.
7. **A citable release** (direction 2) and a short data paper describing method and accuracy.
8. **A corrections channel.** A public form or issue template so a planner can report a wrong or outdated
   row; each report gets a recorded disposition.
9. **Outreach, by the maintainer.** Share the validation labels with the NLR COMPASS team, and the release
   with planning associations, county and municipal associations, and state legislative research offices.

## Steps

1. Build the jurisdiction brief template on the existing generator; ship for Virginia targets.
2. Add the change feed to the release step; it is a diff of two releases.
3. Stand up the query interface over the static release files; no database needed at this size.
4. Assemble the clause library from adopted, data-center-specific rows.
5. Add the corrections template and a disposition log.
6. Draft the data paper once direction 1 has scores.

## Done when

- A planner can go from their jurisdiction's name to a printable brief in two actions.
- Every programmatic answer carries its sources and coverage statement.
- A release diff is published with each release.
- A correction report has a recorded outcome.

## Risks

- **A brief reads as legal advice.** State on each that it is a research summary, name the edition date, and
  point to the government for a determination.
- **A clause library reads as a model ordinance.** Label it as adopted examples and show the range.
- **Generated prose drifts from rows.** Generate from templates over fields; run the existing copy checks.
- **Outreach is the maintainer's decision.** Nothing is sent to an outside organization without it.

## Depends on

Directions 1 to 4 for content. The change feed needs direction 11's release cadence.
