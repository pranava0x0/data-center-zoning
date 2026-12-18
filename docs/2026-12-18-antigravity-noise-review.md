# Antigravity noise-screener review · December 18, 2026

Candidate session: “Data Center Noise Ordinance UX Improvement,” Antigravity conversation
`8299dbfa-2142-429c-8913-daf1976ebece`, workspace `data center digital twin`. Reviewed the actual
merged source at `8435f0d`, including follow-up fixes through `c637758`, rather than relying on the session
summary. [PR 16](https://github.com/pranava0x0/datacentermodeling/pull/16) is merged. No files in that
workspace were changed by this review. The nine proposal-screener tests pass locally.

## Findings

1. **High: Python and browser ordinance verdicts disagree.** `tools/screen_proposal.py`, around line 438,
   computes `pass_ordinance` from night dB(A) and dB(C) only. A caller can supply `day_dba`, but it is never
   used in the verdict. The browser's `viz/iso9613.js` checks daytime limits too. Reproduction: a grid-mode
   10 MW chiller proposal, home distance 150 m, day limit 45 and night limit 55 yields 49.8 dB(A).
   Python returns true; feeding that same receiver level to `evaluateOrdinance` returns false with one
   daytime violation. This is a software parity finding using custom limits, not a claim about any real law.
2. **High: the CLI's general verdict omits physical zoning setback and generator-rule semantics.**
   The Python result checks only `pass_night and pass_dbc`; its ordinance dictionary accepts arbitrary keys
   but `setback_m`, `measurement_point`, mode-specific exemptions and testing rules do not affect the
   verdict. The JavaScript evaluator has explicit branches for these rules. The CLI cannot be treated as
   an interchangeable batch version of the browser's complete ordinance evaluator. Either implement the
   same semantics with shared fixtures or narrow the Python result's name and document its scope.
3. **Medium: no-receiver calls return a passing verdict.** Calling `evaluateOrdinance` with an empty receiver array returns `pass: true` and zero evaluated receivers, even when all supplied profiles exceed the limits. Reproduced with 80/70 dB(A) profiles and a 50 dB(A) night limit. The UI normally constructs fallback receivers, but other callers of the exported engine can produce this result. Return an indeterminate result or reject the call when no receivers were evaluated.
4. **High: legal presets are uncited composites under a “real US ordinance” selector.** `ORDINANCE_TEMPLATES` has no primary-source URL, instrument, section or effective date. One entry combines Phoenix, AZ and McPherson County, SD; another combines WA, MN and NJ. Their shared numeric and exemption fields cannot be attributed to one adopting authority from this data. Keep them illustrative until each field is sourced separately; do not publish them as adopted requirements.
5. **Review limitation: passing physics parity tests do not validate the legal presets.** The tests check
   constants, selected receiver calculations and several JavaScript verdict regressions. Before importing
   presets into the zoning atlas, tie each legal field to an atlas rule ID, adopted instrument, edition,
   exact source locator, units, measurement point, time window and exceptions. Keep model parameters,
   draft clauses and hypothetical ordinance settings outside the adopted legal-feature export.

The companion contributes useful feature ideas: A/C-weighted comparisons, tonal adjustments, operating-mode
controls, explicit assumptions, shareable configuration and printable briefs. Those UI patterns can inform
an atlas handoff. Its physics model and legal presets should remain a separately identified screening tool;
a modeled result is not an ordinance or permit determination. The atlas's published legal evidence and
COMPASS candidate interchange do not import its modeled values or draft clauses.

All five presets are preserved as held research leads in `data/research/companion-noise-candidates.json`, pinned to the reviewed companion commit. The protective model is explicitly hypothetical. None is promoted to an adopted atlas rule or COMPASS feature.

## Repeat the integration checks

```sh
python3 scripts/review/companion_noise.py --repo "/path/to/data center digital twin"
```

The script reads the companion engines, records its actual Git revision and compares identical receiver inputs. At `8435f0d` all three checks fail (daytime verdict parity, no positive verdict without receivers, and zoning-setback verdict parity). Exit 1 blocks treating the engines as interchangeable. It does not alter the companion repository or claim to validate any real ordinance. The companion's nine existing proposal tests separately pass.
