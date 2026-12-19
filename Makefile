PYTHON ?= python3
.DEFAULT_GOAL := build
.PHONY: build verify uat uat-serial build-timed history collect geography discover-va replay-sample jurisdictions check-all
.PHONY: replay-territory-discovery
replay-territory-discovery:
	$(PYTHON) scripts/review/territorial_discovery_replay.py
.PHONY: research-source-checks
research-source-checks:
	$(PYTHON) scripts/review/capture_public_pdfs.py data/research/territories/2026-12-19/sources.json
	$(PYTHON) scripts/review/capture_public_pages.py data/research/outlying/2026-12-19/pages.json
	$(PYTHON) scripts/review/capture_public_pdfs.py data/research/outlying/2026-12-19/pdfs.json
.PHONY: viewer-build-parity
viewer-build-parity:
	$(PYTHON) scripts/review/viewer_build_parity.py
# Every published site build goes through data checks and browser journeys.
build:
	$(PYTHON) scripts/pipeline/cache_preflight.py
	$(PYTHON) scripts/collectors/virginia/statewide/telecom_right_of_way.py
	$(PYTHON) scripts/pipeline/telecom_state_scope.py
	$(PYTHON) scripts/ordinances/discovery/screen_local_sites.py
	$(PYTHON) scripts/pipeline/validate_screen.py
	$(PYTHON) scripts/ordinances/codebooks/current_editions.py
	$(PYTHON) scripts/ordinances/rules/township_rules.py
	$(PYTHON) scripts/ordinances/rules/georgia_douglas_county.py
	$(PYTHON) scripts/ordinances/codebooks/second_pass_rules.py
	$(PYTHON) scripts/ordinances/codebooks/alternate_publishers.py
	$(PYTHON) scripts/ordinances/codebooks/publish_rules.py
	$(PYTHON) scripts/ordinances/compass/code_sources.py --reuse-export --screen --claims
	$(PYTHON) scripts/ordinances/codebooks/ocr.py --verify
	$(PYTHON) scripts/ordinances/rules/import_sources.py
	$(PYTHON) scripts/pipeline/build.py
# Write the source-change review queue before the blocking pathway guard, so a changed source gets a diff.
	$(PYTHON) scripts/pipeline/ordinance_depth.py
	$(PYTHON) scripts/pipeline/check_pathway_links.py
	$(PYTHON) scripts/pipeline/scope_audit.py
	$(PYTHON) scripts/ordinances/discovery/screen_indirect.py
	$(PYTHON) scripts/ordinances/rules/extract_values.py
	$(PYTHON) scripts/pipeline/worklist.py
	$(PYTHON) scripts/pipeline/worklist.py --basis forecast
	$(PYTHON) scripts/pipeline/worklist.py --basis power
	$(PYTHON) scripts/pipeline/export_gis.py
	$(PYTHON) scripts/pipeline/build_history.py
	$(PYTHON) scripts/pipeline/history_evidence_receipts.py
	$(PYTHON) scripts/pipeline/history_materialization.py --strict
	$(PYTHON) scripts/pipeline/export_permit_geography.py
	$(PYTHON) scripts/pipeline/card_identity_audit.py
	$(PYTHON) scripts/pipeline/check_site_copy.py
	$(PYTHON) scripts/pipeline/audit_descriptions.py
	$(PYTHON) scripts/ordinances/discovery/national_local_screen.py
	$(PYTHON) scripts/pipeline/national_geocheck.py
	$(PYTHON) scripts/pipeline/national_gate.py
	$(PYTHON) scripts/pipeline/validate_federal.py
	$(PYTHON) scripts/pipeline/screen_recall.py
	$(MAKE) research-source-checks
	$(PYTHON) scripts/pipeline/state_scorecard.py
	$(PYTHON) scripts/pipeline/build_coverage.py
	$(PYTHON) scripts/pipeline/build_viewer.py
	$(PYTHON) scripts/pipeline/project_scale.py
	$(PYTHON) scripts/pipeline/validate_compass.py --strict-taxonomy
	$(PYTHON) scripts/pipeline/rank_states.py --check
	$(PYTHON) scripts/pipeline/publish_site.py
	$(PYTHON) -m unittest discover -s tests
	$(PYTHON) -m unittest discover -s tests -p test_publication.py
	$(MAKE) uat
verify: build
# Browser UAT runs its four viewports and the remaining journeys as parallel Chrome processes (UAT_JOBS caps them);
# uat-serial is the single-process reference run with identical assertions.
uat:
	node tests/uat-parallel.mjs
	$(PYTHON) scripts/pipeline/release_summary.py
uat-serial:
	node tests/viewer.mjs
	$(PYTHON) scripts/pipeline/release_summary.py
# Same as build, but every recipe line is timed into output/build-timing.tsv (watch it with tail -f).
build-timed:
	rm -f output/build-timing.tsv
	$(MAKE) build SHELL=scripts/tools/timed-shell.sh
history:
	$(PYTHON) scripts/collectors/virginia/loudoun_county/building_and_zoning_gis.py
	$(PYTHON) scripts/collectors/virginia/loudoun_county/monthly_reports.py
	$(PYTHON) scripts/collectors/virginia/henrico_county/permits.py
	$(PYTHON) scripts/collectors/illinois/elk_grove_village_cook_assessor.py
	$(PYTHON) scripts/collectors/virginia/manassas/development_actions.py
	$(PYTHON) scripts/collectors/virginia/fairfax_county/land_use_cases.py
	$(PYTHON) scripts/collectors/multistate/water_fire_authorizations.py
	$(PYTHON) scripts/collectors/oregon/portland_west_metro.py
	$(PYTHON) scripts/collectors/virginia/statewide/deq_air_permits.py
	$(PYTHON) scripts/collectors/virginia/statewide/deq_water_permits.py
	$(PYTHON) scripts/collectors/multistate/ckan_catalog_csv.py
	$(PYTHON) scripts/collectors/multistate/accela_case_pages.py
	$(PYTHON) scripts/collectors/ohio/history.py
	$(PYTHON) scripts/collectors/ohio/central_ohio_entitlements.py
	$(PYTHON) scripts/collectors/texas/history.py
	$(PYTHON) scripts/collectors/arizona/history.py
	$(PYTHON) scripts/collectors/indiana/history.py
	$(PYTHON) scripts/collectors/tennessee/history.py
	$(PYTHON) scripts/collectors/nevada/history.py
	$(PYTHON) scripts/collectors/mississippi/history.py
	$(PYTHON) scripts/collectors/louisiana/history.py
	$(PYTHON) scripts/collectors/new_mexico/history.py
	$(PYTHON) scripts/collectors/california/history.py
	$(PYTHON) scripts/collectors/georgia/history.py
	$(PYTHON) scripts/collectors/new_york/history.py
	$(PYTHON) scripts/collectors/pennsylvania/history.py
	$(PYTHON) scripts/collectors/minnesota/history.py
	$(PYTHON) scripts/collectors/florida/history.py
	$(PYTHON) scripts/collectors/new_jersey/history.py
	$(PYTHON) scripts/collectors/colorado/history.py
	$(PYTHON) scripts/collectors/oregon/history.py
	$(PYTHON) scripts/collectors/michigan/history.py
	$(PYTHON) scripts/collectors/utah/history.py
	$(PYTHON) scripts/collectors/north_carolina/history.py
	$(PYTHON) scripts/collectors/south_carolina/history.py
	$(PYTHON) scripts/collectors/oklahoma/history.py
	$(PYTHON) scripts/collectors/kentucky/history.py
	$(PYTHON) scripts/collectors/washington/history.py
	$(PYTHON) scripts/collectors/district_of_columbia/history.py
	$(PYTHON) scripts/collectors/iowa/history.py
	$(PYTHON) scripts/collectors/alabama/history.py
	$(PYTHON) scripts/collectors/wisconsin/history.py
	$(PYTHON) scripts/collectors/north_dakota/history.py
	$(PYTHON) scripts/collectors/kansas/history.py
	$(PYTHON) scripts/collectors/connecticut/history.py
	$(PYTHON) scripts/collectors/west_virginia/history.py
	$(PYTHON) scripts/collectors/nebraska/history.py
	$(PYTHON) scripts/collectors/idaho/history.py
	$(PYTHON) scripts/collectors/montana/history.py
	$(PYTHON) scripts/collectors/wyoming/history.py
	$(PYTHON) scripts/collectors/vermont/history.py
	$(PYTHON) scripts/collectors/south_dakota/history.py
	$(PYTHON) scripts/collectors/hawaii/history.py
	$(PYTHON) scripts/collectors/alaska/history.py
	$(PYTHON) scripts/collectors/maryland/history.py
	$(PYTHON) scripts/collectors/massachusetts/history.py
	$(PYTHON) scripts/collectors/arkansas/history.py
	$(PYTHON) scripts/collectors/puerto_rico/history.py
	$(PYTHON) scripts/collectors/multistate/open_data_feeds.py
	$(PYTHON) scripts/collectors/multistate/open_data_release.py
	$(PYTHON) scripts/collectors/multistate/legistar_search.py
	$(PYTHON) scripts/collectors/multistate/legistar_matters.py
	$(PYTHON) scripts/collectors/multistate/meeting_votes.py
	$(PYTHON) scripts/collectors/federal/epa_named_water_permits.py
	$(PYTHON) scripts/collectors/federal/epa_npdes.py
	$(PYTHON) scripts/collectors/federal/epa_npdes_timeline.py
	$(PYTHON) scripts/collectors/federal/decisions.py
	$(PYTHON) scripts/collectors/federal/doe_nepa.py
	$(PYTHON) scripts/collectors/territories/federal_grants.py
	$(PYTHON) scripts/collectors/federal/ferc_orders.py
	$(PYTHON) scripts/collectors/federal/faa_obstruction_evaluations.py
	$(PYTHON) scripts/collectors/federal/faa_letters_california_energy.py
	$(PYTHON) scripts/collectors/federal/epa_npdes_discovery.py
	$(PYTHON) scripts/collectors/federal/usace_regulatory.py
	$(PYTHON) scripts/collectors/federal/usace_virginia_prior_actions.py
	$(PYTHON) scripts/collectors/federal/usace_digital_library.py
	$(PYTHON) scripts/collectors/federal/epa_air_cases.py
	$(PYTHON) scripts/collectors/federal/fast41_dashboard.py
	$(PYTHON) scripts/collectors/federal/usace_consultations.py
	$(PYTHON) scripts/collectors/guam/land_use_referrals.py
	$(MAKE) build
collect:
	$(PYTHON) scripts/ordinances/discovery/fetch_sources.py
geography:
	$(PYTHON) scripts/pipeline/geography.py
discover-va:
	$(PYTHON) scripts/ordinances/discovery/virginia_directory_sweep.py

replay-sample:
	$(PYTHON) scripts/pipeline/replay_transfer_sample.py

# Per-jurisdiction refresh/validation (see docs/jurisdiction-refresh.md).
#   make check-TX     offline replay x2 with the network blocked; byte-compare to the published edition
#   make refresh-TX   live pull with each collector's own flag, re-check, row diff in output/refresh/TX.json
jurisdictions:
	$(PYTHON) scripts/pipeline/jurisdiction.py list
check-all:
	$(PYTHON) scripts/pipeline/jurisdiction.py check --all
check-%:
	$(PYTHON) scripts/pipeline/jurisdiction.py check $*
refresh-%:
	$(PYTHON) scripts/pipeline/jurisdiction.py refresh $*

# Evidence cache (not in git): pack it for any storage, restore it into a fresh clone.
#   make cache-pack DEST=/Volumes/backup     make cache-restore BUNDLE=/Volumes/backup/cache-2026-11-16.tar
cache-pack:
	$(PYTHON) scripts/pipeline/cache_bundle.py pack $(DEST)
cache-restore:
	$(PYTHON) scripts/pipeline/cache_bundle.py restore $(BUNDLE)

.PHONY: telecom site telecom-scope telecom-intake telecom-plan telecom-review telecom-sample telecom-validation telecom-live-check
# Per-state fiber/telecom matrix: validate and regenerate output/telecom/state_scope.* and docs/telecom-state-scope.md.
telecom-scope:
	$(PYTHON) scripts/collectors/virginia/statewide/telecom_right_of_way.py
	$(PYTHON) scripts/pipeline/telecom_state_scope.py
	$(PYTHON) -m unittest tests.test_telecom_state_scope
# Merge researched findings (see docs/telecom-state-research-brief.md):  make telecom-intake FINDINGS=path.json [APPLY=1]
telecom-intake:
	$(PYTHON) scripts/collectors/telecom_intake.py "$(FINDINGS)" $(if $(APPLY),--apply,)
	$(if $(APPLY),$(MAKE) telecom-scope,)
# Split open matrix cells into research work orders:  make telecom-plan OUT=dir [DIM=small_wireless] [STATUS=blocked] [BATCHES=4]
telecom-plan:
	$(PYTHON) scripts/pipeline/telecom_research_plan.py --out "$(OUT)" $(if $(DIM),--dimension $(DIM),) $(if $(STATUS),--status $(STATUS),) --batches $(or $(BATCHES),4)
# Review sheet for one batch before applying it:  make telecom-review FINDINGS=dir/batch-1.json [PLAN=dir/plan.json BATCH=1]
telecom-review:
	$(PYTHON) scripts/pipeline/telecom_batch_review.py "$(FINDINGS)" --report "$(patsubst %.json,%,$(FINDINGS))-report.json" $(if $(PLAN),--plan "$(PLAN)",) $(if $(BATCH),--batch $(BATCH),)
# Reproducible sample for an independent validation pass:
#   make telecom-sample OUT=sample.md [SINCE=ref] [ROWS=20] [ANSWERS=10] [SEED=1] [FLAGS="KY:small_wireless GA:local_row_authority"]
telecom-sample:
	$(PYTHON) scripts/pipeline/telecom_validation_sample.py --out "$(OUT)" $(if $(SINCE),--since $(SINCE),) --rows $(or $(ROWS),20) --answers $(or $(ANSWERS),10) --seed $(or $(SEED),1) $(foreach f,$(FLAGS),--flag $(f))
# Independent-check ledger: status, or batches of every unchecked row and answer for checkers.
#   make telecom-validation [OUT=dir] [SIZE=45]
telecom-validation:
	$(PYTHON) scripts/pipeline/telecom_validation_ledger.py $(if $(OUT),batches --out "$(OUT)" --size $(or $(SIZE),45),status)
# Re-fetch every cited source (robots and crawl delays honored) and report quotes no longer in the live text.
#   make telecom-live-check OUT=dir [STATE=OH]
telecom-live-check:
	$(PYTHON) scripts/pipeline/telecom_live_check.py --out "$(OUT)" $(foreach s,$(STATE),--state $(s))
telecom:
	$(PYTHON) scripts/pipeline/jurisdiction.py telecom
site:
	$(PYTHON) -m unittest tests.test_audit
	$(PYTHON) scripts/collectors/virginia/statewide/telecom_right_of_way.py
	$(PYTHON) scripts/pipeline/telecom_state_scope.py --check
	$(PYTHON) scripts/pipeline/build_viewer.py --snapshot-geography
	$(PYTHON) -m unittest tests.test_map_summary
	$(PYTHON) scripts/pipeline/publish_site.py
	$(PYTHON) -m unittest discover -s tests -p test_publication.py

.PHONY: audit
# Validate the frozen independent-review worksheet and regenerate its score report.
audit:
	$(PYTHON) scripts/pipeline/audit_score.py data/audit/2026-12-18 --out output/audit/2026-12-18.json
	$(PYTHON) -m unittest tests.test_audit

.PHONY: audit-uat
audit-uat:
	node tests/viewer.mjs --audit-only

.PHONY: research-status research-gate compass-interchange
.PHONY: compass-upstream-smoke
COMPASS_PYTHON ?= python3.12
compass-upstream-smoke:
	$(COMPASS_PYTHON) scripts/review/compass_upstream_smoke.py --out "$(or $(OUT),/tmp/atlas-compass-upstream)"
research-status:
	$(PYTHON) scripts/pipeline/national_research_status.py
research-gate:
	$(PYTHON) scripts/pipeline/national_research_status.py --require-exhaustive
compass-interchange:
	$(PYTHON) scripts/pipeline/export_compass_contract.py
	$(PYTHON) -m unittest tests.test_national_interchange
