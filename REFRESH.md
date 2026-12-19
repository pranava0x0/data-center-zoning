# Refresh and release playbook

Use Python 3.9+, the research requirements, Node 22+ and Chrome/Chromium. Set `CHROME_PATH` if Chrome is not
in the default location. Run commands from the repository root. The site is built in `_site/`.

## Snapshot release

Run `make site`, then `make uat`. The first builds from committed research exports and validates publication
contracts, the independent audit worksheet, table joins, hashes and ZIP contents. The second runs the browser
journeys at four viewport sizes and updates `docs/release-checks.md`. A snapshot build does not re-fetch sources
or establish that a law remains in effect. Review `git diff` before committing; retain held records and the
separate technology counts. CI repeats the snapshot and browser gates before Pages publication.

Run `python3 scripts/review/snapshot_replay.py` to verify packaging in an isolated copy of the current working
tree. It omits ignored caches, blocks Python network connections, runs `make site`, and compares the release
ZIP byte-for-byte. The temporary copy and log are retained. This is a snapshot-packaging check, separate from
the full research replay below. On December 18 it reproduced the 41-download package exactly without a cache.

## Research refresh

1. Preserve the working tree and the previous edition. Run `python3 scripts/pipeline/cache_preflight.py`.
   Restore missing pinned evidence with `make cache-restore BUNDLE=/path/to/cache-bundle.tar`. Do not reseal
   changed sources just to pass the gate. The preflight blocks `make verify` before generated outputs change.
2. Use `make jurisdictions` to list state/territory components. `make check-TX` replays twice offline and checks
   sibling isolation; `make refresh-TX` uses each collector's live-fetch mode and writes a row diff. Substitute
   the relevant code. Inspect `output/refresh/TX.json` and the collector's holds/errors. Do not run collectors
   sharing a source index concurrently.
3. For a full history replay, run `make history`. Its ordered collectors and the final build are defined in
   the Makefile. This is substantially broader than a snapshot release. Some publishers require manual
   capture; record the capture method and date, with official bytes and locators.
4. For telecom, run `make telecom-scope`, `make telecom-validation`, and an appropriately bounded
   `make telecom-live-check OUT=tmp/live-check STATE=TX`. Review quote and currency failures. New provisions
   require an independent checker; update the ledger only from actual verdicts.
5. Run `make verify` after the pinned cache is restored and research changes are reviewed. This rebuilds
   offline and includes the full unit and browser gates. It can take several minutes; live refresh timing
   depends on publisher delays and reachability. Do not use `--seal-new` for existing changed claims.
6. Inspect the release counts and diffs, holds, source-change queue, moratorium register and audit status.
   Build the checksummed archive with `make site` and run `make uat` for the exact resulting HTML bytes.
   A DOI, cache host or remote release archive must be provisioned separately; a local ZIP is not a DOI.

## Review cadence

Monthly: moratoria, pending actions and priority localities. Quarterly: remaining reviewed authorities and
telecom live quotes. Annually: national roster inputs and COMPASS upstream audit. These are operating targets;
no scheduled source-refresh job is configured. The Pages job validates snapshots and does not refresh law.

Record the date, jurisdictions attempted, sources retrieved, elapsed review minutes, rows published/held and
actual token usage when available in a dated research note. Do not estimate missing token counts as zero.
Keep unresolved work in [backlog.md](backlog.md), with evidence links and a dated disposition.
