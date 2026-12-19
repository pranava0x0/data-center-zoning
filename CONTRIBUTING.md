# Contributing a record or correction

Propose a change with the record ID, issuing jurisdiction, official source URL, document title and edition,
exact section/page, a short verbatim passage and the supported correction. Distinguish adopted text, proposals,
guidance, applications and individual decisions. Include adoption/effective/expiry dates only when evidenced.
A location does not establish the issuing authority. Leave unknowns explicit.

Use an issue or pull request in this repository. For a new locality, begin with the collection protocol in
[README.md](README.md). Preserve exceptions, units and comparators; a failed retrieval does not prove there is
no rule. Respect publisher restrictions and document any manual source capture. New claims require review
and a pinned source; never update existing fingerprints merely to make a build pass.

Run `make site` and `make uat` for publication changes. Research changes also require the pinned cache and
`make verify`; see [REFRESH.md](REFRESH.md). Independent audit reviewers should use the blind worksheet and
[protocol](docs/accuracy-audit.md), record their actual identity and time, and retain adjudication notes.
Do not claim an independent review of your own collection work.
