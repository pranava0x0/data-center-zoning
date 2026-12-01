# Direction 11 · Keep it current and affordable

Ordinances on this subject change monthly. A snapshot dated November 15, 2026 loses value quickly, and an
expired moratorium left in the current edition is a published error.

## Where it stands

- One edition, cutoff November 15, 2026.
- `make check-XX` and `make refresh-XX` exist per state and territory; 55 of 55 offline replays pass. There is
  no per-locality refresh command and no schedule.
- The evidence cache is about 10 GB (11.7 GB logical, 73,272 files) and lives outside git, restored from a
  bundle by hand.
- CI builds the site from committed snapshots and runs browser journeys. It does not run collectors.
- Token use was recorded once, for early work. Telecom cost and review time per batch are unmeasured.
- The repo has 2,014 tracked files, including generated outputs and screenshots.
- No backlog file; open work is spread across `issues.md`, the audit and coordination notes.

## What to build

1. **A refresh playbook** at the repo root: order of collectors, which are live, which need manual capture,
   expected run time, and what to check after.
2. **Tiered cadence.** Monthly for moratoria, pending-change queues and the top target jurisdictions.
   Quarterly for the remaining targets. Annually for the national frame and the upstream COMPASS audit.
3. **Scheduled change detection.** A job that re-fetches pinned sources, compares hashes, and opens a review
   item with a diff for each change. It never reseals a pin.
4. **Agenda and calendar monitoring** for the target jurisdictions: planning-commission and governing-body
   agendas searched for the discovery terms; hits go to the pending-change queue. An unreachable calendar is
   reported as unreachable.
5. **Numbered editions.** Each release archived with its inputs and exports; the prior edition stays
   downloadable. Expired and stayed moratoria are moved out of the current edition by a check, not by memory.
6. **Cache hosting.** Put the evidence bundle in object storage with a manifest and hashes so a fresh checkout
   can restore it with one command. Record what cannot be redistributed.
7. **Cost ledger.** Per run: jurisdictions attempted, documents fetched, model tokens, review minutes, rows
   published. This prices every other direction.
8. **Repository hygiene.** Move generated logs and screenshots out of git or into release artifacts; keep
   committed snapshots that the offline build needs.
9. **One backlog file**, with the open items from the audit and issues consolidated and linked to these
   plans.
10. **A contributor path**: how an outside reviewer proposes a row or a correction, and what evidence a row
    needs to be accepted.

## Steps

1. Write the refresh playbook from what `make history` already does.
2. Add `scripts/pipeline/detect_changes.py`; run it by hand for one month before scheduling it.
3. Add the moratorium-expiry check to `make verify`.
4. Add the cost ledger to the collectors' common entry point.
5. Host the cache bundle; change `make cache-restore` to fetch by manifest.
6. Create `backlog.md` and move open items into it.
7. Add a scheduled workflow for change detection once the false-positive rate is known.

## Done when

- A second edition ships with a published diff from the first.
- A fresh checkout restores the cache and passes `make verify` with documented commands only.
- Each run writes a ledger entry.
- No moratorium past its end date appears as current.

## Risks

- **Publishers that refuse automated retrieval.** Respect it. Use manual capture and record the method.
- **Noisy diffs.** Page chrome changes without the text changing. Diff the extracted passage, not the page.
- **Unattended publishing.** Scheduled jobs open review items. They do not publish.
- **Single maintainer.** The playbook and the contributor path are what let someone else run a refresh.

## Depends on

Nothing to start. Direction 3 supplies the target list and the diff mechanism.
