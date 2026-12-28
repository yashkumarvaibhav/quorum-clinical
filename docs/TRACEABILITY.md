# Where each requirement is built and tested

| Requirement | Implementation | Verification | State |
|---|---|---|---|
| Configurable local or external PostgreSQL | quorum/cli.py, store.py | test_cli_privacy_and_sites, test_linkage | Built |
| Hospital-scoped identity continuity and key mismatch | store.py, schema.sql | test_linkage, test_load, test_cli_privacy_and_sites | Built |
| Calendar days, age before shift, consistent offsets | clean.py | test_birthday_and_rules, test_load | Built |
| Typed measurements, generic names, exact duplicates, uncertain rows | clean.py, two JSON vocabularies, measure.py, schema.sql | test_load, test_birthday_and_rules, test_panel_after_death_keeps_evidence | Built for documented vocabulary |
| Reconciled outcomes, rollback and replacement | load.py, schema.sql | test_load, test_replacement_is_atomic | Built |
| Direct file recount and row checks | check.py, load.py | test_swapped_before_copy, test_replacement_is_atomic | Built |
| Operator answer and suppression | cli.py, load.py | test_cli_privacy_and_sites, test_load | Built |
| Invented adversarial inputs | tests/generate.py | tests/test_data.py, CI synthetic-data | Built |
| Manager approval and reversal, actor and timestamp, immutable originals, independent recount and earlier releases | operations.sql, count.sql, questions.sql, operations.py | test_operations, product.mjs | Built for synthetic protein panels |
| Field-level validity, sex and new clinical codes | clean.py, schema.sql | test_recount, test_code_and_sex, test_brand, test_code_only_products | Built |
| Measurement limits, conversions and coverage | measure.py, cli.py | test_ifcc_boundary, test_bounds_for_every_test, test_range_and_conversion, test_held | Built |
| Independent membership and replay integrity | check.py, load.py | test_same_count_wrong_members, test_unchanged_replay_still_verifies | Built |
| Safe diagnostics and progress | diagnostic.py, cli.py | test_missing_header, test_invalid_csv_location, test_progress | Built |
| Long decimals, trimmed codes, high values and unfamiliar tests | measure.py, check.py, clean.py | test_precision, test_trim_codes, test_unfamiliar_lab_and_extremes | Built |
| Typed, bounded question language and exact thresholds | plan.py | test_invalid, test_duplicate, test_exact_number | Built |
| Aggregate HTTP endpoint and hospital-bound login | api.py, access.py, questions.sql | test_isolation, test_coverage_and_novel_plan | Built |
| Independent membership and relative days | questions.sql, load.py | test_verifier_disagrees_same_size, test_relative_days_and_boundaries | Built |
| Minimum, symmetric difference, audit and persistence | questions.sql | test_seed_and_refusals, test_simultaneous_and_restart | Built |
| Atomic brief decision, replay and operator output | load.py, cli.py, questions.sql | test_reload_and_cli, test_snapshot_and_release_rollback | Built |
| Reviewed names, product aliases and insulin families | catalog.py, clean.py, conditions.json, observations.json | test_catalog, test_closed_labels | Built |
| OR, exclusions, repeated events, bounded days, latest lab | plan.py, count.sql | test_family_and_exclusion, test_day_count_and_latest, test_invalid_extensions | Built |
| Indexed projection and independent source-row recount before the decision lock | indexes.sql, count.sql, questions.sql | test_simultaneous_and_restart, test_verifier_disagrees_same_size, test_snapshot_and_release_rollback | Built |
| FastAPI, exact JSON, offline docs, local provisioning, safe search | api.py, access.py, load.py | test_docs_search_and_guardrails, test_isolation | Built |
| End-to-end timing under concurrency | scripts/benchmark.py | docs/reports/engine.md | Local operator measurement |
| Known denominators before first decision and on replay | load.py, questions.sql | test_first_exclusion_and_known_groups, test_brief_too_close_to_population | Built |
| First administrator, invitations, scrypt, throttling, revocation, role gates and demo isolation | accounts.py, access.py, accounts.sql, api.py | test_accounts, test_demo_boundaries | Built |
| Own history and redacted officer log | api.py, accounts.sql, questions.sql | test_accounts | Built |
| Connected plan builder, personal history, officer view, manager and admin operations and packaged launch | web/src/product.tsx, Builder.tsx, Logbook.tsx, client.ts, quorum/static, api.py | tests/browser.py, web/tests/product.mjs, CI connected-browser | Built |
| Historical background protection and expired credentials | load.py, questions.sql, accounts.sql | test_old_population_survives_replacement, test_expired_invitations_and_sessions | Built |
| Independent packaged landing sample, slider and simulated count disagreement | web/server/sample.ts, vite.config.ts, Landing.tsx, product.tsx | demo.test.mjs, product.mjs | Built |
| Ranked clinical search, plain questions, distinct product scope, independently verified counts and lab holds | catalog.py, questions.sql, api.py, Builder.tsx, client.ts, product.tsx | test_common_names_before_single_products, test_coverage_and_novel_plan, product.mjs | Built |
| Earlier visible question or known group for the officer only | load.py, questions.sql, accounts.sql, api.py, Logbook.tsx | test_officer_comparison_is_earlier_visible_and_redacted, product.mjs | Built |
| Private load summary before file detail | cli.py | test_reload_and_cli, test_cli_privacy_and_sites | Built |
| Load history, file reconciliation, bounded logical positions and sample failures | load.py, probes.py, operations.sql, Manager.tsx | test_reports_and_replacement, product.mjs | Built from upgrade onwards |
| Directory, activation, role changes, block and restore, last administrator and password pacing | accounts.sql, accounts.py, Admin.tsx | test_accounts, test_directory_and_competing_admins, product.mjs | Built |
| Reviewed everyday aliases, compressed public files and landing startup | catalog.py, api.py, product.tsx, Cloud.tsx | test_everyday_names, test_compression_only_for_public_files, product.mjs, Lighthouse | Built |
| One JSON draft, local catalog resolution, exact evidence and no automatic repairs | planner.py, evidence.py, drafts.py | test_planner.py, test_grounding.py, draft_examples.py | Built |
| Account and hospital isolation, durable drafts, versioned steps, active time and spending limits | drafts.sql, access.py | test_review_restart_and_run_once, test_limits_are_atomic, test_budget, test_failures_and_limits | Built |
| Clickable clarification replies and source words, keyboard and touch, single-use review and explicit transfer to a manual plan | Planning.tsx, product.tsx, Builder.tsx, api.py | tests/browser.py, product.mjs, test_planner.py | Built for normal and demo researcher sign-in |
| Screening, approved clarification choices, unsupported requests, local confirmation and missing or invented values | screening.py, planner.py, evidence.py | test_planner.py, test_grounding.py | [Checks and limits](reports/planner-draft.md) |
| Session-scoped demo drafts, separate evaluation quota, shared budget and 30-, 40-, 80- or 120-case live command | drafts.sql, access.py, scripts/planner_eval.py | test_screen_and_offline, test_benchmark_uses_drafts_only, product.mjs | [Live comparison](reports/planner-live.md) |
| Hemoglobin and HbA1c separation, timestamp precision | catalog.py, tests/test_accounts.py | test_hemoglobin_is_not_glycated_hemoglobin, test_officer_comparison_is_earlier_visible_and_redacted | Verified |
| Review hints, original numeric spans, strict cutoffs and accent-aware screening | evidence.py, screening.py, planner.py, drafts.py, Planning.tsx, Builder.tsx | test_grounding.py, test_screening.py, test_measurement_cases_and_reservation, product.mjs | [Live results and limitations](reports/planner-live.md) |
| Typed intent, original measurements, source unit conversion, event scope and unsupported operations | intent.py, quantities.py, evidence.py, screening.py, planner.py | test_intent.py, test_grounding.py, planner_new.py | [Live comparison](reports/planner-intent.md) |
| Completed plan binding, missing criteria, clarification resolution and manual review | drafts.sql, access.py, drafts.py, Planning.tsx, Builder.tsx, product.tsx | test_planner.py, tests/browser.py, web/tests/product.mjs | [Review and limitations](reports/planner-intent.md) |
| One call per screened input, closed outbound vocabulary, clinical shortlist and explicit unsupported scope | language.py, screening.py, intent.py, planner.py | test_review.py, test_planner.py, planner_styles.py | [Measurements and limits](reports/planner-review.md) |
| Three review outcomes, versioned binding and changed-answer checks | evidence.py, drafts.sql, drafts.py, Planning.tsx, Builder.tsx | test_review.py, intent_cases.jsonl, product.mjs | [Review](reports/planner-review.md) |
| Multilingual wording, original evidence coordinates, local spelling choices | phrases.py, language.py, screening.py, evidence.py, Workspace.tsx | test_phrases.py, test_review.py, product.mjs | [Independent evaluation](reports/planner-language.md) |
| Confirm saved filters, resume after a new screened answer and distinguish user confirmation | drafts.py, planner.py, Planning.tsx, Builder.tsx | test_model_followup_needs_real_reply_only, test_one_click_only_approves_displayed_proposal, test_blocked_quantity_cannot_be_confirmed, product.mjs | [Checks and limits](reports/planner-language.md) |
| Same-reading limits, first and latest usable days, distinct days and duplicate clauses | plan.py, count.sql, indexes.sql | test_ordered_measurements_and_day_counts, test_generated_histories, test_first_recount_bypasses_projection, test_identical_clauses_are_idempotent | [Counting](reports/counting.md) |
| Full written timestamps, lifespan and prescription evidence | clean.py, check.py, questions.sql | test_whole_timestamp, test_impossible_starts_and_conflicts, test_nonprescription_labels, test_contradictory_product | Built |
| Two previous groups plus candidate, historical and reviewed releases, stale loads | questions.sql, accounts.sql, access.py, load.py | test_three_way_subtraction, test_first_exclusion_and_known_groups, test_correction_preserves_releases_in_both_directions, test_reject_stale_count_rules | Built for signed three-group comparisons |
| Evidence-bound selections and review on phone and desktop | intent.py, language.py, evidence.py, planner.py, api.py, Builder.tsx, client.ts, product.tsx | test_first_lab_selection, test_bound_evidence, test_separate_day_evidence, test_ordinal_cannot_disappear, test_first_anchor_cannot_borrow_a_later_high, tests/browser.py, web/tests/product.mjs | [Verification](reports/counting.md) |
| Redundant first flags on plain anchors, mixed age and measurement ranges, time windows and source positions | intent.py, planner.py, evidence.py, phrases.py | tests/test_anchors.py, test_corpus_and_every_changed_answer | [Starting events and age ranges](reports/planner-anchors.md) |
| Per-hospital AI off, internal and single approved external service, separate demo, officer stop and admin registration | ai.py, ai.sql, access.py, drafts.py, Ai.tsx | test_ai.py, product.mjs | Built |
| Recorded body before dispatch, cancellation at handoff, receipt access, default and shortened expiration, startup and periodic deletion | ai.py, ai.sql, api.py, drafts.sql | test_ai.py, tests/browser.py | [Test results and limits](reports/ai-control.md) |
| External personal wording, one-click corrected questions and replies, internal free wording and independent replay | screening.py, language.py, phrases.py, planner.py, Workspace.tsx, Planning.tsx | test_ai.py, test_grounding.py, ai_language.jsonl, planner_eval.py | [Evaluation](reports/ai-control.md) |
| Whole-question checks, child age follow-up, hospital rewrites and version 3 draft enforcement | planner.py, evidence.py, language.py, phrases.py, screening.py, drafts.py, drafts.sql | test_casual.py, test_previous_filter_checks_cannot_authorize_a_count, test_ai.py | [Casual questions and limits](reports/casual-language.md) |
| Destination details, local times, retention and approval of corrected wording | Ai.tsx, Workspace.tsx, Planning.tsx, localTime.ts, Logbook.tsx, Manager.tsx, Officer.tsx | tests/browser.py, product.mjs, operations.mjs | [Phone and desktop checks](reports/casual-language.md) |
| Online replacement, schema upgrades, first-load key race | store.py, load.py, accounts.sql, operations.sql, health.sql | test_first_key, test_during_replacement, test_no_downgrade | Built |
| Exact historical comparisons after parity filtering | questions.sql | test_signed_support_oracle, test_three_way_subtraction, test_old_population_survives_replacement | Built |
| Bounded manual queue, per-session permissions and per-request decisions | api.py, access.py, accounts.sql, questions.sql | test_burst_keeps_every_actor_and_denies_bad_sessions, scripts/capacity.py | Built |
| Sign-in throttling without sleeping in a transaction | accounts.py, accounts.sql | test_accounts, test_throttled_address_holds_no_database_lock | Built |
| Asynchronous model wait and cancellable approval handoff | drafts.py, ai.py, access.py | test_slow_dispatch_releases_worker_and_connection, test_stop_while_connecting, test_deadline_interrupts_slow_service | Built |
| Health, liveness, database compatibility and safe incident events | health.py, health.sql, api.py, access.py | test_health_version_and_redacted_failures, test_database_unreachable_at_start | Built |
| AI policy still loading when a reviewer presses Enter or clicks Review plan | product.tsx, Workspace.tsx | web/tests/product.mjs holds the first policy response | Built |
| Read-only or missing grants, late three-group refusal after 5,000 distinct earlier groups | health.py, questions.sql | test_readiness_needs_writable_database_and_count_grant, test_late_triple_in_long_history | Built |
| Immediate keyboard navigation after simulated unit approval | Manager.tsx | web/tests/operations.mjs checks approval focus and next navigation | Built |
| Burst, interruption, outage, sign-in and simulated AI timings | scripts/capacity.py, tests/test_capacity.py, tests/test_ai.py | [Two rounds and operator procedures](reports/capacity.md) | Measured locally |
| Standalone 4,000-person fictional hospital, whole-group release gate, private visitor histories and restricted database role | invented.py, exhibit.py, exhibit.sql, access.py | tests/test_exhibit.py | Built |
| Public one-click roles, invented-data banner, HTTPS, install, update, rollback and restart | server/, public.py, Landing.tsx, product.tsx | web/tests/public.mjs, scripts/public_release.py, public-fixture CI job | [Local checks](reports/online.md) |
| Rolling IP and visitor quotas, atomic UTC spend, AI fallback and isolation | limits.json, limits.py, accounts.py, exhibit.sql, drafts.sql, ai.sql, Planning.tsx | tests/test_limits.py, tests/test_exhibit.py, scripts/public_load.py | [Quota checks](reports/online.md) |
| Fifty ordinary questions, reverse-order decisions, 60 simultaneous visitors and mobile landing | questions.sql, access.py, public.py | scripts/public_questions.py, scripts/public_burst.py, web/tests/public.mjs | [Measured locally](reports/online.md) |
| Measured aggregate profiles, source labelling, empty local demo and loaded-folder precedence | scripts/demo_profile.py, invented.py, api.py, source.ts | tests/test_exhibit.py | [Source and limits](reports/online.md) |
| One React landing page, pre-rendered first controls, release-checked sample counts | Landing.tsx, server/prerender.mjs, scripts/demo_landing.py, early.js | tests/test_exhibit.py, web/tests/public.mjs, web/tests/product.mjs | [Browser measurements](reports/online.md) |
