---
name: simplification-2
status: active
issue: 460
priority: P2
trunk: main
steps:
  record-index:
    issue: 437
    requires: []
    pr: [461, 508, 509, 511, 512, 703]
    checks:
      - tests/test_record_index_proof.py:
          - test_the_seven_record_index_steps_are_proved
    moved_from:
      plan: simplification
      step: record-index
      reason: split
      description: Its design is settled and plan simplification is done, so the step continues in this plan.
  schema-check-once:
    issue: 494
    requires: []
    branch: s2/schema-check-once
    base: main
    pr: 501
    checks:
      - tests/test_schema_cache.py:
          - test_a_check_checks_each_schema_file_against_the_metaschema_once
  index-frontmatter:
    issue: 495
    requires: []
    branch: s2/index-frontmatter
    base: s2/schema-check-once
    pr: 507
    checks:
      - tests/test_index.py:
          - test_a_check_reads_each_schema_bound_file_once
          - test_a_rule_cannot_change_a_shared_parsed_value
  index-vocabulary:
    issue: 496
    requires: []
    branch: claude/sleepy-feynman-060cf5
    base: main
    pr: 508
    checks:
      - tests/test_index.py:
          - test_a_check_parses_each_frontmatter_once_per_loader
  index-documents:
    issue: 497
    requires: []
    branch: s2/index-documents
    base: main
    pr: 512
    checks:
      - tests/test_index.py:
          - test_a_check_reads_each_file_once
          - test_a_check_parses_each_python_source_once
          - test_a_rule_cannot_change_a_shared_document_or_syntax_tree
  index-walk:
    issue: 498
    requires: []
    branch: s2/index-walk
    base: s2/index-documents
    pr: 515
    checks:
      - tests/test_index.py:
          - test_a_check_walks_each_repository_once
  index-schemas:
    issue: 499
    requires: []
    branch: s2/index-schemas
    base: main
    pr: 510
    checks:
      - tests/test_schema_cache.py:
          - test_a_check_loads_each_schema_location_once
  index-query:
    issue: 500
    requires: []
    branch: claude/jolly-johnson-yl6ubl
    base: main
    pr: 511
    checks:
      - tests/test_query_repositories.py:
          - test_query_of_all_repositories_reads_each_file_once
  unreferenced-symbols:
    issue: 440
    requires: [record-index]
    branch: s2/unreferenced-symbols
    base: s2/index-walk
    pr: 520
    checks:
      - tests/test_symbols.py:
          - test_a_public_symbol_no_other_module_test_or_record_names_is_a_warning
          - test_a_reference_or_an_entry_point_or_a_reason_clears_the_warning
    moved_from:
      plan: simplification
      step: unreferenced-symbols
      reason: split
      description: It counts references through the record index, so it moves with record-index.
  confirm-comments:
    requires: []
    branch: claude/modest-gates-uih2ig
    base: main
    pr: 459
    checks:
      - tests/test_sync.py:
          - test_a_closed_issue_is_confirmed_only_from_its_fetched_comments
          - test_an_issue_closed_before_the_sync_gets_its_met_at_comment_once
      - tests/test_plan_records.py:
          - test_reviewed_step_closes_only_its_issue_and_records_proof
  malformed-record-crash:
    issue: 534
    requires: []
    branch: s2/malformed-record-crash
    base: s2/pinned-docs-match-release
    pr: 627
    checks:
      - tests/test_sync.py:
          - test_malformed_nested_field_is_a_sync_error_naming_the_record
  sync-root-flag:
    issue: 535
    requires: []
    branch: s2/sync-root-flag
    base: s2/reachable-indexes
    pr: 606
    checks:
      - tests/test_sync.py:
          - test_sync_root_before_github_is_kept
          - test_sync_write_with_github_is_rejected
  results-and-apply-errors:
    issue: 536
    requires: []
    branch: s2/results-and-apply-errors
    base: s2/malformed-input-guard
    pr: 629
    checks:
      - tests/test_adoption_results.py:
          - test_adoption_reports_a_malformed_results_file_without_a_traceback
      - tests/test_contested_step.py:
          - test_a_failed_write_ends_an_apply_run_with_exit_2_not_a_traceback
  github-paging:
    issue: 537
    requires: []
    branch: s2/github-paging
    base: s2/results-and-apply-errors
    pr: 630
    checks:
      - tests/test_contested_step.py:
          - test_github_pulls_read_every_page_of_a_pull_requests_commits
  symbols-once:
    issue: 538
    requires: []
    branch: s2/symbols-once
    base: s2/github-paging
    pr: 631
    checks:
      - tests/test_index.py:
          - test_a_check_analyses_the_python_sources_once
  check-hot-paths:
    issue: 539
    requires: []
    branch: s2/check-hot-paths
    base: s2/symbols-once
    pr: 632
    checks:
      - tests/test_check_hot_paths.py:
          - test_glob_tests_compare_strings_not_paths
          - test_yaml_loaders_use_libyaml_when_present
          - test_one_assessment_per_index
          - test_field_refs_reuse_the_parsed_frontmatter
  self-check-fixture:
    issue: 540
    requires: []
    branch: s2/self-check-fixture
    base: s2/test-git-isolation
    pr: 614
    checks:
      - tests/test_self_check_fixture.py:
          - test_the_self_check_fixtures_are_session_scoped_and_shared
          - test_tests_of_the_live_checkout_use_the_shared_fixtures
  hoist-lazy-imports:
    issue: 541
    requires: []
    branch: s2/hoist-lazy-imports
    base: s2/check-hot-paths
    pr: 633
    checks:
      - tests/test_module_map.py:
          - test_only_cycle_breaking_or_gherkin_deferring_imports_are_lazy
          - test_no_stdlib_import_sits_inside_a_function
  leaf-types-module:
    issue: 542
    requires: []
    branch: s2/leaf-types-module
    base: s2/hoist-lazy-imports
    pr: 634
    checks:
      - tests/test_leaf_module.py:
          - test_the_leaf_module_imports_only_kinds
          - test_no_leaf_symbol_is_imported_inside_a_function
          - test_each_leaf_symbol_has_one_home
      - tests/test_module_map.py:
          - test_only_cycle_breaking_or_gherkin_deferring_imports_are_lazy
  index-only-reads:
    issue: 543
    requires: []
    branch: s2/index-only-reads
    base: s2/leaf-types-module
    pr: 635
    checks:
      - tests/test_index.py:
          - test_a_check_reads_each_record_file_once
          - test_record_diagnostics_point_at_the_field_they_name
          - test_a_check_of_this_repository_reads_each_file_once
  load-config-sections:
    issue: 544
    requires: []
    branch: s2/load-config-sections
    base: s2/index-only-reads
    pr: 636
    checks:
      - tests/test_config_sections.py:
          - test_maps_and_adoption_are_parsed_on_the_config
          - test_absent_sections_are_empty
  one-fence-reader:
    issue: 545
    requires: []
    branch: s2/one-fence-reader
    base: s2/load-config-sections
    pr: 637
    checks:
      - tests/test_blocks.py:
          - test_every_reader_of_fences_agrees
  frontmatter-key-lines:
    issue: 546
    requires: []
    branch: s2/frontmatter-key-lines
    base: s2/one-fence-reader
    pr: 638
    checks:
      - tests/test_tracking.py:
          - test_step_prs_ignores_a_bool
  module-jobs:
    issue: 547
    requires: []
    branch: s2/module-jobs
    base: s2/frontmatter-key-lines
    pr: 639
    checks:
      - tests/test_module_jobs.py:
          - test_run_git_returns_the_process_for_any_exit_code
          - test_only_revision_starts_git
          - test_no_module_writes_the_relative_path_display_again
          - test_the_names_other_modules_import_are_public
    review:
      by: Ltilak13
      note: Pull request 761 changed the cited test test_the_names_other_modules_import_are_public, because in_namespace became the constant IN_NAMESPACE in kinds. The assertion that callable(schemas.in_namespace) went, and the test now checks that cycles.IN_NAMESPACE is schemas.IN_NAMESPACE. It still proves that the name cycles imports is public and shared.
      at: 6d117e1a5018a1436abf31f6609c266403a83d5e
      date: 2026-12-16
  proof-judgment:
    issue: 548
    requires: []
    branch: s2/proof-judgment
    base: s2/module-jobs
    pr: 640
    checks:
      - tests/test_proof_judgment.py:
          - test_judge_returns_the_outcome_and_its_text
          - test_one_scenario_proof_reads_the_same_for_a_criterion_a_step_and_a_feature
          - test_e019_reports_a_done_step_whose_review_the_sync_does_not_accept
  sync-plan-shape:
    issue: 549
    requires: []
    branch: s2/sync-plan-shape
    base: s2/proof-judgment
    pr: 641
    checks:
      - tests/test_sync_plan_shape.py:
          - test_every_finding_about_an_item_comes_from_a_fact
          - test_a_new_fact_is_one_function_in_facts
          - test_plan_reads_github_from_one_snapshot_and_settings_from_one_options
          - test_sync_options_read_the_flags_and_the_environment_in_one_place
  split-sync-module:
    issue: 550
    requires: []
    branch: s2/split-sync-module
    base: s2/sync-plan-shape
    pr: 642
    checks:
      - tests/test_module_jobs.py:
          - test_the_github_adapter_and_ubiq_next_have_their_own_modules
          - test_only_revision_starts_git
      - tests/test_symbols.py:
          - test_shipped_contracts_resolve_and_their_test_references_exist
  tracking-package-decision:
    decides: tracking-package
    requires: []
    branch: docs/tracking-package-decision
    pr: 903
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision tracking-package by merging pull request 903."
      at: ea6e6d7734192565497ce4432c2ad930bb53d05f
      date: 2026-12-18
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  tracking-package:
    requires: [tracking-package-decision]
    branch: claude/epic-franklin-146d26-tracking-package
    base: main
    pr: 915
    checks:
      - tests/test_module_jobs.py:
          - test_only_the_github_adapter_opens_a_network_connection
      - tests/test_module_map.py:
          - test_a_module_in_a_package_is_drawn_by_its_dotted_name_inside_its_package
  checked-package-decision:
    decides: checked-package
    requires: []
    branch: claude/sweet-keller-nuiq4e
    base: main
    pr: 953
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision checked-package by merging pull request 953."
      at: f61d312f0d7a57f490de256a624022136f054d9f
      date: 2026-12-20
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  checked-package:
    requires: [checked-package-decision]
    branch: claude/sweet-keller-nuiq4e-checked-package
    base: claude/sweet-keller-nuiq4e
    pr: 952
    checks:
      - tests/test_module_jobs.py:
          - test_the_checked_package_holds_exactly_the_modules_that_read_the_check_marker
  finish-command:
    priority: P3
    requires: []
    branch: claude/sweet-keller-nuiq4e-finish-command
    base: claude/sweet-keller-nuiq4e-checked-package
    pr: 962
    checks:
      - tests/test_local_checks_match_ci.py:
          - test_the_finish_script_runs_each_check_command_of_the_quality_and_test_jobs_of_ci
          - test_agents_md_names_the_finish_script_and_lists_the_commands_it_runs
  architecture-page:
    priority: P3
    requires: []
    branch: claude/sweet-keller-nuiq4e-architecture-page
    base: claude/sweet-keller-nuiq4e-finish-command
    pr: 961
    checks:
      - tests/test_architecture_page.py:
          - test_the_page_lists_each_package_of_ubiq_with_its_docstring
          - test_a_package_that_the_page_lacks_fails_the_check_until_the_page_is_rewritten
          - test_a_package_without_a_docstring_fails_the_check
          - test_every_module_the_page_names_exists_and_ubiq_yaml_scans_the_page
          - test_agents_md_routes_to_the_architecture_page
  done-plans-aside:
    priority: P3
    requires: []
    branch: claude/sweet-keller-nuiq4e-done-plans-aside
    base: claude/sweet-keller-nuiq4e-readme-install-first
    pr: 959
    checks:
      - tests/test_plan_folders.py:
          - test_a_plan_in_the_done_folder_is_done
          - test_a_done_plan_is_still_a_plan_record_and_is_listed_in_the_plans_readme
      - tests/test_plan_index_subfolders.py:
          - test_the_plan_list_stays_in_the_folder_above_every_plan_when_a_done_folder_sorts_first
      - tests/test_plan_scripts_read_done_plans.py:
          - test_the_acceptance_script_reads_the_plans_in_both_folders
          - test_the_prototype_section_script_finds_a_step_of_a_done_plan_by_its_pull_request
          - test_the_decision_gate_reads_the_plans_of_a_revision_in_both_folders
      - tests/test_cited_test_edits.py:
          - test_a_record_that_moved_to_another_folder_keeps_its_earlier_entries_without_a_report
      - tests/test_cited_checks_fail_on_base.py:
          - test_a_record_that_only_moved_to_another_folder_cites_nothing_new
  done-plan-move:
    requires: [done-plans-aside]
    branch: claude/sweet-keller-nuiq4e-done-plan-move
    base: claude/sweet-keller-nuiq4e-done-plans-aside
    pr: 965
    checks:
      - tests/test_move_done_plans.py:
          - test_a_done_plan_and_its_feature_file_move_and_a_plan_with_work_stays
          - test_links_to_a_moved_plan_and_links_inside_it_reach_the_same_files
          - test_a_link_in_code_is_left_alone_and_a_file_that_is_not_markdown_is_reported
          - test_a_second_run_moves_nothing
          - test_the_record_prs_job_moves_done_plans_before_the_maps_and_commits_both_sides_of_a_move
          - test_a_plan_in_the_plans_folder_is_not_done
  readme-install-first:
    priority: P3
    requires: []
    branch: claude/sweet-keller-nuiq4e-readme-install-first
    base: claude/sweet-keller-nuiq4e-architecture-page
    pr: 960
    checks:
      - tests/test_readme.py:
          - test_the_install_and_the_first_check_come_before_the_skill_installation
  cli-shared-setup:
    issue: 551
    requires: []
    branch: s2/cli-shared-setup
    base: s2/cli-parser-guard
    pr: 609
    checks:
      - tests/test_cli_options.py:
          - test_root_and_json_options_share_one_definition
  cli-error-contract:
    issue: 552
    requires: []
    branch: s2/cli-error-contract
    base: s2/cli-shared-setup
    pr: 610
    checks:
      - tests/test_cli_error_contract.py:
          - test_next_exits_zero_on_invalid_config
          - test_sync_github_invalid_config_is_exit_2_on_stderr
          - test_text_errors_go_to_stderr_in_every_command
          - test_adoption_plan_error_goes_to_stderr
  dead-code-sweep:
    issue: 553
    priority: P3
    requires: []
    branch: s2/dead-code-sweep
    base: main
    pr: 653
    checks:
      - tests/test_dead_code.py:
          - test_each_vulture_whitelist_entry_names_a_name_vulture_reports
          - test_every_scenario_step_definition_matches_a_feature_or_spec_step
          - test_the_check_docstring_names_every_diagnostic_code_the_code_emits
  long-check-functions:
    priority: P3
    requires: []
  typed-work-records:
    priority: P3
    requires: []
  configured-record-paths:
    priority: P3
    requires: []
  test-git-isolation:
    issue: 554
    requires: []
    branch: s2/test-git-isolation
    base: s2/first-run-finding
    pr: 613
    checks:
      - tests/test_git_isolation.py:
          - test_global_and_system_configuration_are_not_read
          - test_commit_uses_the_fixed_identity
  repo-tests-marker:
    issue: 556
    requires: []
    branch: s2/repo-tests-marker
    base: s2/self-check-fixture
    pr: 615
    checks:
      - tests/test_repo_marker.py:
          - test_the_repo_marker_selects_the_self_check_and_not_a_library_test
          - test_a_replacement_that_changes_nothing_fails
  workflow-code-to-scripts:
    issue: 557
    requires: []
    branch: s2/workflow-code-to-scripts
    base: s2/repo-tests-marker
    pr: 616
    checks:
      - tests/test_sync.py:
          - test_pull_request_workflow_checks_base_code_and_previews_head_code
      - tests/test_release_version.py:
          - test_release_workflow_runs_its_logic_from_the_script
          - test_release_version_update
  cancel-superseded-runs:
    issue: 559
    requires: []
    branch: s2/cancel-superseded-runs
    base: s2/release-dry-run
    pr: 618
    checks:
      - tests/test_workflow_concurrency.py:
          - test_pull_request_runs_are_grouped_per_pull_request_and_cancelled_when_superseded
  sync-check-quota:
    issue: 560
    requires: []
    branch: s2/sync-check-quota
    base: s2/cancel-superseded-runs
    pr: 619
    checks:
      - tests/test_sync.py:
          - test_pull_request_workflow_checks_base_code_and_previews_head_code
  sync-apply-queue:
    issue: 561
    requires: []
    branch: s2/sync-apply-queue
    base: s2/sync-check-quota
    pr: 620
    checks:
      - tests/test_sync_queue.py:
          - test_only_a_pull_request_run_gives_way_to_a_newer_run_that_will_apply
          - test_the_apply_job_skips_a_superseded_run_and_caches_scenarios_by_commit_of_main
  edited-skips-sync:
    requires: []
    branch: quota/edited-trigger
    base: main
    pr: 706
    checks:
      - tests/test_sync.py:
          - test_an_edited_pull_request_syncs_only_when_its_base_changes
  sync-check-shared-reads:
    requires: []
    branch: quota/shared-reads
    base: quota/edited-trigger
    pr: 707
    checks:
      - tests/test_sync.py:
          - test_the_base_and_head_checks_of_one_job_read_github_once
          - test_sync_check_shares_its_reads_and_caches_only_what_the_base_commit_decides
  check-skips-proof-comments:
    requires: []
    branch: perf/sync-github-reads
    base: perf/schema-validation
    pr: 749
    checks:
      - tests/test_sync.py:
          - test_a_check_that_ignores_derived_facts_does_not_read_the_comments_of_closed_issues
  snapshot-skips-closed-links:
    requires: []
    branch: perf/skip-closed-blocked-by
    base: perf/sync-github-reads
    pr: 750
    checks:
      - tests/test_requires_links.py:
          - test_the_sync_does_not_read_the_links_of_a_closed_issue_and_plans_the_same
  sync-check-named-pr:
    requires: []
    branch: quota/charge-named-pr
    base: quota/shared-reads
    pr: 708
    checks:
      - tests/test_sync.py:
          - test_sync_check_charges_a_finding_on_the_base_to_the_pull_request_it_names
  apply-reports-errors:
    requires: []
    branch: quota/apply-errors
    base: main
    pr: 721
    checks:
      - tests/test_sync.py:
          - test_pull_request_apply_reports_main_findings_without_failing
  github-etags:
    requires: []
    branch: quota/etag-reads
    base: quota/apply-errors
    pr: 722
    checks:
      - tests/test_sync.py:
          - test_a_read_sends_the_stored_etag_and_a_304_answers_from_the_stored_body
          - test_a_stored_body_is_never_served_without_a_304_for_it
          - test_each_page_of_a_paginated_read_has_its_own_etag
          - test_the_sync_workflows_keep_the_github_etags_in_a_cache_that_main_saves_and_pull_requests_restore
  merged-from-closed-list:
    requires: []
    branch: quota/fewer-reads
    base: quota/etag-reads
    pr: 723
    checks:
      - tests/test_sync.py:
          - test_a_listed_pull_request_in_the_closed_list_costs_no_read_of_its_own
  compare-reads-used:
    requires: []
    branch: perf/fewer-compare-reads
    base: quota/fewer-reads
    pr: 752
    checks:
      - tests/test_landed_steps.py:
          - test_a_sync_reads_whether_a_stacked_pull_request_reached_the_trunk_only_when_that_decides_something
      - tests/test_pr_evidence.py:
          - test_no_plan_changes_with_the_reachability_that_reachable_used_leaves_out
  concurrent-reads:
    requires: []
    branch: perf/concurrent-reads
    base: perf/fewer-compare-reads
    pr: 753
    checks:
      - tests/test_concurrent_reads.py:
          - test_reads_through_the_pool_give_the_same_result_and_requests_for_every_allowed_size
          - test_a_sync_prints_the_same_with_the_pool_as_without_it
          - test_the_number_of_workers_is_one_validated_setting
          - test_writes_stay_one_at_a_time_and_in_order_with_the_pool
          - test_a_rate_limit_refusal_in_the_pool_is_final_and_reported_once
          - test_the_pool_raises_the_error_of_the_first_item_that_failed_and_stops_the_items_after_it
          - test_two_threads_that_share_reads_ask_github_once_for_one_url
          - test_conditional_reads_keep_their_replies_and_counts_right_under_threads
  required-checks-review:
    issue: 562
    requires: []
    branch: ci/require-three-checks
    base: main
    pr: 714
    checks:
      - tests/test_adoption_workflow.py:
          - test_each_required_ci_job_reports_on_every_pull_request_and_skips_below_the_stack_top
  macos-test-timeout:
    requires: []
  toolchain-deadlines:
    issue: 563
    requires: []
    branch: s2/toolchain-deadlines
    base: s2/sync-apply-queue
    pr: 621
    checks:
      - tests/test_toolchain_deadlines.py:
          - test_license_is_an_spdx_string_read_by_the_required_setuptools
          - test_remote_actions_are_pinned_by_commit
          - test_an_updater_covers_github_actions
  local-checks-match-ci:
    issue: 564
    requires: []
    branch: s2/local-checks-match-ci
    base: s2/toolchain-deadlines
    pr: 622
    checks:
      - tests/test_local_checks_match_ci.py:
          - test_pytest_options_live_in_pyproject
          - test_agents_md_lists_each_quality_command_of_ci
          - test_recipe_script_installs_into_its_own_environment_with_the_pinned_pre_commit
  lint-type-scope:
    issue: 565
    priority: P3
    requires: []
    branch: s2/lint-type-scope
    base: s2/dead-code-sweep
    pr: 654
    checks:
      - tests/test_lint_type_scope.py:
          - test_ruff_states_its_rule_selection
          - test_ci_lints_every_python_file_outside_the_research_prototypes_and_the_starter
          - test_the_package_ships_the_typed_marker
  commit-author-check:
    issue: 566
    requires: []
    branch: s2/commit-author-check
    base: s2/local-checks-match-ci
    pr: 623
    checks:
      - tests/test_check_commit_authors.py:
          - test_human_commits_pass_and_history_before_base_is_ignored
          - test_agent_author_fails
          - test_agent_co_author_trailer_fails
          - test_human_co_author_trailer_passes
  spec-stale-statements:
    issue: 567
    requires: []
    branch: s2/spec-stale-statements
    base: s2/adoption-board
    pr: 600
    checks:
      - tests/test_spec_statements.py:
          - test_spec_lists_w012_the_criterion_form_of_w017
          - test_spec_does_not_claim_the_schemas_copy_the_tracking_fields
          - test_spec_cites_the_decision_that_is_in_force
          - test_spec_names_every_symbol_record
          - test_spec_does_not_name_plans_as_the_only_records
  guide-stale-sections:
    issue: 568
    requires: []
    branch: s2/guide-stale-sections
    base: s2/spec-stale-statements
    pr: 601
    checks:
      - tests/test_guide_commands.py:
          - test_command_block_names_every_subcommand
          - test_guide_has_no_roadmap_or_second_quick_start
  goals-readme-trim:
    issue: 569
    requires: []
    branch: s2/goals-readme-trim
    base: s2/guide-stale-sections
    pr: 602
    status: done
    review:
      by: Ltilak13
      note: The README has no "Acceptance continuity" section, no "last three goals" sentence and no rule of one active plan per goal. Its index lists self-adoption-goal, its assessment section names `checks:`, and "Criterion issues" is a pointer to github-sync.md. The architecture, organization and assessment sections stay, because other records link to them.
      at: 5b4891cf777a891fbab7d950ce6d7f0cae6c6843
      date: 2026-12-14
      untestable: The step trims prose; no executable test can decide that a README says enough.
  fact-homes-refresh:
    issue: 570
    requires: []
    branch: s2/fact-homes-refresh
    base: s2/goals-readme-trim
    pr: 603
    checks:
      - tests/test_fact_homes_current.py:
          - test_policy_has_no_stale_diagram_claims
          - test_policy_names_the_diagram_checks
          - test_unbuilt_decision_is_a_closing_note
          - test_glossary_names_only_existing_commands
  one-home-for-repeated-facts:
    issue: 571
    requires: []
    branch: s2/one-home-for-repeated-facts
    base: s2/fact-homes-refresh
    pr: 604
    checks:
      - tests/test_one_home.py:
          - test_features_page_keeps_no_hand_list_of_records
          - test_plan_and_goal_schemas_reference_the_one_review_definition
  stability-page:
    issue: 573
    priority: P1
    requires: []
    branch: s2/stability-page
    base: s2/cli-error-contract
    pr: 611
    checks:
      - tests/test_cli_options.py:
          - test_help_groups_every_command_exactly_once
  reachable-indexes:
    issue: 574
    requires: []
    advances:
      - goal: human-agent-readability-goal
        criterion: AC9
    branch: s2/reachable-indexes
    base: s2/one-home-for-repeated-facts
    pr: 605
    checks:
      - tests/test_reachable_indexes.py:
          - test_the_generated_decision_list_links_each_record_by_a_relative_path
          - test_a_stale_plan_list_fails_the_check_and_maps_write_fixes_it
          - test_every_decision_and_plan_is_reachable_from_the_readme_by_relative_links
    edits:
      - test: tests/test_reachable_indexes.py::test_every_decision_and_plan_is_reachable_from_the_readme_by_relative_links
        why: "now also lists the plans in docs/plans/done (done-plans-aside), so they stay reachable; assertions unchanged"
  record-index-proof:
    issue: 575
    requires: []
    checks:
      - tests/test_record_index_proof.py:
          - test_the_seven_record_index_steps_are_proved
    pr: 703
  status-follows-proof:
    issue: 576
    priority: P1
    requires: []
    branch: s2/status-follows-proof
    base: s2/warning-noise
    pr: 595
    checks:
      - tests/test_plan_records.py:
          - test_a_proposed_plan_has_no_step_with_proof
          - test_a_goal_that_an_active_plan_advances_is_not_proposed
    edits:
      - test: tests/test_plan_records.py::test_a_proposed_plan_has_no_step_with_proof
        why: "now also reads the plans in docs/plans/done (done-plans-aside); assertions unchanged"
      - test: tests/test_plan_records.py::test_a_goal_that_an_active_plan_advances_is_not_proposed
        why: "now also reads the plans in docs/plans/done (done-plans-aside); assertions unchanged"
  decisions-log-state:
    issue: 577
    priority: P1
    requires: []
    branch: s2/decisions-log-state
    base: s2/status-proof-warnings
    pr: 597
    checks:
      - tests/test_decision_records.py:
          - test_index_shows_whether_an_accepted_decision_is_built
          - test_a_decision_without_built_is_not_listed_as_built
  gap-fields:
    priority: P3
    requires: []
  governance-example:
    issue: 580
    requires: []
    branch: s2/governance-example
    base: s2/decisions-log-state
    pr: 598
    checks:
      - tests/test_goal_governance.py:
          - test_query_baseline_note_lives_with_the_research_notes
  warning-noise:
    issue: 581
    requires: []
    branch: s2/warning-noise
    base: main
    pr: 594
    checks:
      - tests/test_unrouted_steps.py:
          - test_a_step_that_has_not_started_does_not_warn
      - tests/test_constant_fields.py:
          - test_a_boolean_that_holds_its_default_does_not_warn_but_one_that_departs_from_it_does
      - tests/test_plan_records.py:
          - test_a_plan_may_omit_its_trunk_and_defaults_to_main
    edits:
      - test: tests/test_constant_fields.py::test_a_boolean_that_holds_its_default_does_not_warn_but_one_that_departs_from_it_does
        why: "Decision 0051 sets the default of constant_fields.min_records to 3, so the test's two records set it to 2; assertions unchanged"
  default-departures:
    requires: [warning-noise]
    branch: claude/cool-galileo-23jary-default-fields
    base: claude/cool-galileo-23jary
    pr: 934
    checks:
      - tests/test_constant_fields.py:
          - test_a_value_that_departs_from_the_default_while_a_record_omits_the_field_does_not_warn
  constant-fields-decision:
    requires: []
    branch: claude/great-hypatia-4kd3kq
    base: main
    pr: 1012
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision constant-fields by merging pull request 1012."
      at: b0548320aea7e0a0a0b962ae1e32d47b35ca4a3b
      date: 2026-12-21
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  constant-fields:
    requires: [constant-fields-decision]
    branch: claude/great-hypatia-4kd3kq-prototype
    base: claude/great-hypatia-4kd3kq
    pr: 1011
    checks:
      - tests/test_constant_fields.py:
          - test_a_field_that_fewer_than_three_records_set_does_not_warn_by_default
          - test_constant_fields_min_records_sets_how_many_records_must_set_a_field
          - test_a_threshold_below_two_or_not_a_whole_number_is_invalid
          - test_a_field_whose_schema_gives_a_constant_reason_does_not_warn
          - test_an_empty_or_non_string_constant_reason_is_e008
          - test_a_constant_reason_off_an_object_property_is_e008
          - test_a_constant_reason_on_a_field_with_two_values_is_a_stale_w018_at_the_annotation
      - tests/test_unrouted_steps.py:
          - test_this_repository_reports_no_constant_field
  record-hygiene:
    priority: P3
    requires: []
  adoption-board:
    issue: 583
    priority: P1
    requires: []
    branch: s2/adoption-board
    base: s2/governance-example
    pr: 599
    checks:
      - tests/test_adoption.py:
          - test_unknown_row_cites_the_criterion_that_proves_it
          - test_precommit_config_rewrites_the_scorecard
  audit-closeout:
    requires: []
  pinned-docs-match-release:
    issue: 584
    priority: P1
    requires: []
    branch: s2/pinned-docs-match-release
    base: s2/ci-health-flag
    pr: 625
    checks:
      - tests/test_release_version.py:
          - test_pinned_docs_cannot_name_what_their_tag_lacks
  first-run-finding:
    issue: 585
    priority: P1
    requires: []
    advances:
      - goal: quick-adoption-goal
        criterion: AC4
    branch: s2/first-run-finding
    base: s2/stability-page
    pr: 612
    checks:
      - tests/test_ubiq.py:
          - test_init_first_check_is_silent_and_init_lists_candidates
          - test_init_says_why_no_candidates
  malformed-input-guard:
    issue: 586
    requires: []
    branch: s2/malformed-input-guard
    base: s2/malformed-record-crash
    pr: 628
    checks:
      - tests/test_malformed_input_guard.py:
          - test_a_malformed_record_field_never_ends_a_command_in_a_traceback
  cli-parser-guard:
    issue: 587
    requires: []
    branch: s2/cli-parser-guard
    base: s2/generated-reference-blocks
    pr: 608
    checks:
      - tests/test_reference_blocks.py:
          - test_no_option_is_defined_at_two_levels_without_a_suppressed_default
          - test_every_subcommand_is_in_the_generated_command_list
  structure-lint-ratchet:
    issue: 588
    requires: []
    branch: s2/structure-lint-ratchet
    base: s2/split-sync-module
    pr: 643
    checks:
      - tests/test_lint_structure.py:
          - test_new_structure_violation_fails_lint
  generated-reference-blocks:
    issue: 589
    requires: []
    branch: s2/generated-reference-blocks
    base: s2/sync-root-flag
    pr: 607
    checks:
      - tests/test_reference_blocks.py:
          - test_a_stale_reference_block_is_reported_and_maps_write_repairs_it
          - test_repository_docs_hold_current_reference_blocks
          - test_every_subcommand_is_in_the_generated_command_list
  status-proof-warnings:
    issue: 590
    requires: []
    branch: s2/status-proof-warnings
    base: s2/status-follows-proof
    pr: 596
    checks:
      - tests/test_status_proof_warnings.py:
          - test_a_proposed_goal_that_an_active_plan_advances_is_w024
          - test_a_proposed_decision_that_a_document_cites_is_w022
          - test_the_sync_and_next_note_a_proposed_plan_with_most_steps_proved
  ci-health-flag:
    issue: 591
    requires: []
    branch: s2/ci-health-flag
    base: s2/commit-author-check
    pr: 624
    checks:
      - tests/test_ci_health.py:
          - test_failure_rate_counts_failures_and_timeouts_but_not_superseded_pull_request_runs
          - test_p90_is_the_nearest_rank_of_the_run_times
          - test_evaluate_names_only_the_metrics_over_their_limit
          - test_workflow_is_scheduled_states_every_limit_and_writes_no_issue
  release-recipe-tag:
    issue: 592
    priority: P1
    requires: []
    branch: claude/fervent-archimedes-f8j7ll
    base: s2/structure-lint-ratchet
    pr: 644
    checks:
      - tests/test_no_code_checks.py:
          - test_the_recipe_takes_the_ubiq_hook_from_the_checkout_not_from_the_pinned_tag
          - test_the_recipe_fails_when_the_example_has_no_ubiq_pin_to_replace
  release-dry-run:
    issue: 593
    requires: []
    branch: s2/release-dry-run
    base: s2/workflow-code-to-scripts
    pr: 617
    checks:
      - tests/test_release_version.py:
          - test_release_dry_run_covers_what_the_release_pins_and_runs
  release-wait-shared:
    priority: P3
    requires: []
    branch: s2b/scripts-commands
    base: s2b/plan
    pr: 886
    checks:
      - tests/test_command_shape.py:
          - test_the_release_script_waits_for_checks_with_the_push_script_loop
          - test_a_failed_check_names_the_failure_text_the_caller_gives
  adoption-measure-once:
    priority: P3
    requires: []
    branch: s2b/scripts-commands
    base: s2b/plan
    pr: 886
    checks:
      - tests/test_command_shape.py:
          - test_adoption_with_results_measures_the_repository_once
  candidate-data:
    priority: P3
    requires: []
    branch: s2b/views
    base: s2b/records
    pr: 882
    checks:
      - tests/test_views_shape.py:
          - test_map_sync_reads_no_record_again_and_keeps_no_one_entry_tables
  candidate-state:
    priority: P3
    requires: []
    branch: s2b/views
    base: s2b/records
    pr: 882
    checks:
      - tests/test_views_shape.py:
          - test_the_state_of_a_map_candidate_is_decided_once_on_the_candidate
  query-filters:
    priority: P3
    requires: []
    branch: s2b/views
    base: s2b/records
    pr: 882
    checks:
      - tests/test_views_shape.py:
          - test_query_filters_travel_as_one_value_and_the_repository_query_lives_in_query
  unreachable-branches:
    priority: P3
    requires: []
    branch: s2b/check
    base: s2b/sync
    pr: 884
    checks:
      - tests/test_core_shape.py:
          - test_unreferenced_takes_no_modules_it_never_reads
          - test_a_delimiter_states_every_field_and_its_qualified_pattern_is_never_none
          - test_restated_values_reads_the_document_without_a_fallback_parse
          - test_the_tolerant_feature_reader_returns_only_its_scenarios
          - test_support_check_builds_diagnostics_without_a_renamed_constructor
          - test_a_state_diagram_renders_from_facts_without_reading_the_record
  delimiter-parsed-once:
    priority: P3
    requires: []
    branch: s2b/check
    base: s2b/sync
    pr: 884
    checks:
      - tests/test_core_shape.py:
          - test_a_delimiter_compiles_from_the_values_config_validated_not_the_raw_mapping
  config-validation-helpers:
    priority: P3
    requires: []
    branch: s2b/check
    base: s2b/sync
    pr: 884
    checks:
      - tests/test_core_shape.py:
          - test_config_tests_a_mapping_in_one_helper
          - test_a_malformed_map_preset_is_invalid_config_with_a_typo_hint
          - test_each_sync_default_is_stated_once_where_config_reads_it
  lenient-vocabulary:
    priority: P3
    requires: []
    branch: s2b/records
    base: s2b/check
    pr: 883
    checks:
      - tests/test_core_shape.py:
          - test_a_lenient_repository_graph_reads_a_linked_field_as_the_scan_does
          - test_no_reader_takes_a_lenient_flag_beside_the_index_that_holds_it
    edits:
      - test: tests/test_core_shape.py::test_no_reader_takes_a_lenient_flag_beside_the_index_that_holds_it
        why: "Decision 0043 moves the readers into the package `ubiq.checked`, so the test imports them from their new paths; assertions unchanged"
  scan-errors-always-kept:
    priority: P3
    requires: []
    branch: s2b/records
    base: s2b/check
    pr: 883
    checks:
      - tests/test_index_shape.py:
          - test_check_reports_an_unscannable_schema_pattern_beside_the_other_diagnostics
  sync-thin-wrappers:
    priority: P3
    requires: []
    branch: s2b/sync
    base: s2b/scripts-commands
    pr: 885
    checks:
      - tests/test_sync_shape.py:
          - test_the_sync_has_no_one_line_wrappers_for_attention_stacks_printing_or_feature_paths
          - test_a_desired_item_derives_its_close_reason_from_deferred
  step-pull-coverage:
    priority: P3
    requires: []
    branch: s2b/sync
    base: s2b/scripts-commands
    pr: 885
    checks:
      - tests/test_sync_shape.py:
          - test_only_landed_spells_the_step_marker_and_the_issue_fields_of_a_pull_request
          - test_only_landed_filters_the_closed_pull_requests_that_landed_a_step
          - test_only_proof_maps_each_step_to_whether_it_is_proved
  label-prefix-on-options:
    priority: P3
    requires: []
    branch: s2b/sync
    base: s2b/scripts-commands
    pr: 885
    checks:
      - tests/test_sync_shape.py:
          - test_the_label_prefix_is_a_setting_of_the_run_not_of_each_desired_item
  step-spans:
    priority: P3
    requires: []
    branch: s2b/sync
    base: s2b/scripts-commands
    pr: 885
    checks:
      - tests/test_sync_shape.py:
          - test_one_parser_reads_the_step_spans_of_a_plan
          - test_open_and_closed_pull_requests_build_their_shared_fields_once
  tracked-stacks:
    priority: P3
    requires: []
    branch: s2b/sync
    base: s2b/scripts-commands
    pr: 885
    checks:
      - tests/test_sync_shape.py:
          - test_the_snapshot_carries_the_tracked_records_once_and_plan_derives_their_stacks
  sync-action-table:
    priority: P3
    requires: []
    branch: s2b/sync
    base: s2b/scripts-commands
    pr: 885
    checks:
      - tests/test_sync_shape.py:
          - test_one_table_classifies_each_action_for_drift_and_the_reports
  record-prs-out-of-planner:
    priority: P3
    requires: []
    branch: s2b/sync
    base: s2b/scripts-commands
    pr: 885
    checks:
      - tests/test_sync_shape.py:
          - test_the_record_prs_mode_lives_in_landed_and_reads_github_through_public_methods
  index-carries-config:
    priority: P3
    requires: []
    branch: claude/ubiq-merge-order-reorient-2ss9wx
    base: s2b/views
    pr: 889
    checks:
      - tests/test_index_shape.py:
          - test_no_function_takes_a_configuration_or_root_beside_the_index_that_holds_it
          - test_bound_schema_takes_no_root_it_never_read
          - test_only_the_listed_functions_create_an_index_when_the_caller_passes_none
    issue: 897
  index-carries-config-cited:
    issue: 907
    priority: P3
    requires: []
    branch: claude/ubiq-merge-order-reorient-2ss9wx-index-cited
    base: claude/ubiq-merge-order-reorient-2ss9wx
    pr: 895
    checks:
      - tests/test_index_shape.py:
          - test_the_functions_that_cited_tests_call_take_the_index_alone
  generated-block-table:
    priority: P3
    requires: []
  kind-table:
    priority: P3
    requires: [typed-work-records]
  plan-issue-decision:
    decides: sync-opens-plan-issues
    requires: []
    branch: pi/plan-issue-decision
    base: main
    pr: [682, 677]
    status: done
    review:
      by: Ltilak13
      note: Ltilak13 accepted decision 0026 by merging pull request 677, the top layer of its stack.
      at: b6859eb394afd09f6764e24ef6979156b9eaab63
      date: 2026-12-14
      untestable: A decision is a judgment; no test can decide whether the sync should open a plan's issue.
  plan-issue-optional:
    requires: []
    branch: pi/plan-issue-optional
    base: pi/plan-issue-decision
    pr: 681
    checks:
      - tests/test_plan_records.py:
          - test_a_plan_may_omit_its_issue
          - test_the_sync_reads_a_plan_without_an_issue
  plan-issue-opened:
    requires: []
    branch: pi/plan-issue-opened
    base: pi/plan-issue-optional
    pr: 680
    checks:
      - tests/test_plan_issue.py:
          - test_an_active_plan_without_an_issue_opens_one_with_its_marker
          - test_a_step_becomes_a_sub_issue_of_the_issue_that_carries_the_plan_marker
          - test_the_step_links_wait_as_pending_while_the_same_run_opens_the_plan_issue
          - test_the_plan_issue_is_created_before_the_steps_that_wait_on_it
          - test_the_sync_reads_the_sub_issues_of_the_plan_issue_it_found_by_its_marker
          - test_the_marker_of_a_plan_that_mirrors_no_issue_is_no_orphan
  plan-issue-write-back:
    requires: []
    branch: pi/plan-issue-write-back
    base: pi/plan-issue-opened
    pr: 679
    checks:
      - tests/test_landed_steps.py:
          - test_set_plan_issue_adds_the_field_after_the_status
          - test_record_prs_writes_the_issue_the_sync_opened_for_an_active_plan
  fewer-commands-own-issue:
    requires: []
    branch: pi/fewer-commands-own-issue
    base: pi/plan-issue-write-back
    pr: 678
    checks:
      - tests/test_plan_issue.py:
          - test_plan_fewer_commands_never_borrows_issue_460
  decision-queue-own-issue:
    requires: []
    branch: pi/decision-queue-own-issue
    base: pi/accept-plan-issue-decision
    pr: 754
    checks:
      - tests/test_plan_issue.py:
          - test_plan_decision_queue_never_borrows_issue_118
  shared-primitive-refs:
    requires: []
    branch: claude/upbeat-cori-b0l77c-shared-primitive-refs
    base: claude/upbeat-cori-b0l77c-long-plan-map
    pr: 1028
    checks:
      - tests/test_schema_primitives.py:
          - test_no_schema_restates_a_primitive
  schema-fields-decision:
    requires: []
    branch: claude/upbeat-cori-b0l77c-schema-fields-decision
    base: claude/upbeat-cori-b0l77c-shared-primitive-refs
    pr: 1027
    decides: schema-field-names
  long-plan-map:
    requires: []
    branch: claude/upbeat-cori-b0l77c-long-plan-map
    base: claude/upbeat-cori-b0l77c
    pr: 1029
    checks:
      - tests/test_dogfood_diagrams.py:
          - test_a_long_list_of_steps_is_written_as_its_count
          - test_a_list_of_exactly_the_limit_is_still_written_out
          - test_a_long_list_of_implementing_pull_requests_is_written_as_its_count
  plural-field-pairs:
    requires: [schema-fields-decision, long-plan-map]
    branch: claude/upbeat-cori-b0l77c-plural-field-pairs
    base: claude/upbeat-cori-b0l77c-schema-fields-decision
    pr: 1026
    checks:
      - tests/test_field_names.py:
          - test_a_plural_that_is_a_list_of_its_singular_does_not_warn
          - test_a_plural_that_holds_something_else_warns_at_the_plural
          - test_a_plural_that_is_not_a_list_warns
          - test_an_es_plural_is_compared_too
          - test_names_are_compared_across_schema_files_and_the_message_names_both_files
          - test_a_reason_on_the_property_silences_the_warning
          - test_a_blank_or_non_string_reason_is_e008
          - test_a_schema_bound_to_a_data_file_is_not_compared
          - test_this_repository_reports_no_plural_field_name
  list-field-names:
    requires: [schema-fields-decision, plural-field-pairs]
    branch: claude/upbeat-cori-b0l77c-list-field-names
    base: claude/upbeat-cori-b0l77c-plural-field-pairs
    pr: 1025
    checks:
      - tests/test_field_names.py:
          - test_a_property_that_takes_a_value_or_a_list_of_it_warns
          - test_a_one_of_with_unrelated_branches_does_not_warn
          - test_a_reason_silences_the_one_or_many_rule
          - test_this_repository_reports_no_one_or_many_field_name
  one-field-shape:
    requires: [schema-fields-decision, list-field-names]
    branch: claude/upbeat-cori-b0l77c-one-field-shape
    base: claude/upbeat-cori-b0l77c-list-field-names
    pr: 1024
    checks:
      - tests/test_field_names.py:
          - test_a_name_with_two_shapes_warns_at_the_later_property
          - test_a_name_with_one_shape_in_two_schemas_does_not_warn
          - test_a_reason_takes_the_property_out_of_the_comparison
          - test_a_property_that_narrows_another_under_a_condition_is_not_a_second_shape
          - test_a_ref_that_only_annotates_a_property_of_its_target_is_not_a_second_shape
          - test_this_repository_reports_no_field_name_warning
  edits-cite-checks:
    requires: [schema-fields-decision]
    branch: claude/upbeat-cori-b0l77c-edits-cite-checks
    base: claude/upbeat-cori-b0l77c-one-field-shape
    pr: 1023
    checks:
      - tests/test_proof_check.py:
          - test_an_edits_entry_for_a_test_the_record_does_not_cite_is_e020_at_the_entry
          - test_an_edits_entry_on_a_step_with_no_checks_is_e020
          - test_only_the_edits_entries_the_record_does_not_cite_are_e020
          - test_an_edits_entry_for_a_test_the_feature_does_not_cite_is_e020
          - test_an_edits_entry_for_a_test_the_criterion_does_not_cite_is_e020
---

# Simplify ubiq's internals, part 2

Plan [simplification](done/simplification.md) left two steps open for design: `record-index` and `unreferenced-symbols`. Their design is settled, so they move here, and plan `simplification` is done. Like that plan, a step gets `checks:` in the pull request that starts its work, which cites the tests that prove it. See [plan behavior](../github-sync.md#plan-behavior) for how each step syncs.

`unreferenced-symbols` starts after `record-index`, so it counts references through the same index.
`confirm-comments` is tracked by its pull request and has no issue, and it needs no other step first. The audit steps are in the [Audit steps](#audit-steps) section.

- `record-index`: One index replaces the two frontmatter parsers and their caches: `_read` and `_parse_once` in [schemas.py](../../src/ubiq/schemas.py), whose process-wide cache is keyed on the text, and `_read_fields` and `parse_frontmatter` in [records.py](../../src/ubiq/records.py), whose cache is keyed on the path and modification time. Each repository gets one index for one command, and every rule reads the corpus through it. [Decision 0017](../decisions/0017-one-record-index-per-run.md) holds the design. `record-index` is the umbrella for the [record index steps](#record-index-steps) below.
- `unreferenced-symbols`: A new warning reports each public symbol of a module under `symbols.coverage` that has no reference in code, tests, or a record. It counts references from all three. Entry points are exempt without a record: the scripts in `[project.scripts]`, the commands in the CLI command table, and plugin hooks. Any other symbol is exempt when its symbol record sets the optional field `unreferenced` to the reason. `form: entry-point` is not an exemption, because [decision 0009](../decisions/0009-function-forms.md) makes `form` say how a function is implemented, not who calls it. The warning runs alongside vulture. Widening `symbols.coverage` is out of scope.
- `confirm-comments`: After `bot-markers`, `_fact_confirm` in sync.py still reads a `bot_markers` key from each issue, and only tests set it. The proof comments come from `GitHub.with_comments`, which adds `ubiq_comments`, and `_proof_markers` keeps only the comments by `BOT`. Remove the `bot_markers` read, and make the tests feed `ubiq_comments`, so they still show that a person's comment with the proof marker does not confirm a step and the bot's comment does.

## Record index steps

Lucas approved the record index design on 2026-12-07, and [decision 0017](../decisions/0017-one-record-index-per-run.md) records it: what the index holds, its guarantees, the alternatives, and how it interacts with `query`, dependencies, and explain. The steps below carry it out. They land later through one integration pull request, which follows [integration pull request](../agents/add-work.md#integration-pull-request): it names itself in each step's `pr`, keeps `issue` on every step that has one, `record-index` (#437) included, and cites each step's tests in `checks:`. `record-index` is proved when its seven steps are.

The order matters, but these steps have no issues yet, so their `requires` stay empty until the sync opens them, and the order is stated here. `schema-check-once` lands first. `index-frontmatter` follows it and adds the index. `index-vocabulary`, `index-documents`, and `index-walk` follow in that order. `index-schemas` and `index-query` need only `index-frontmatter`. `index-frontmatter`, `index-vocabulary`, and `index-documents` change readers only; `index-walk` changes selection, which carries the most risk, so it comes after the reads are settled.

Each step keeps the suite green and cites a test that fails on `main`. The counting tests patch `Path.read_text`, `yaml.load`, `ast.parse`, `Glob.walk`, or `check_schema` on a fixture repository, so they fail on `main` and pass after the step.

- `schema-check-once`: The `schema-cache` step was to check each schema against the metaschema once per check, but a check of this repository on 981fb11 makes 361 metaschema checks for 18 schema files. Find the paths that check a schema again, such as `_annotations` and `bound_schema` in [schemas.py](../../src/ubiq/schemas.py), and check each schema file once per check. Check: `test_a_check_checks_each_schema_file_against_the_metaschema_once`.
- `index-frontmatter`: Add `src/ubiq/index.py` with `Entry.text` and `Entry.frontmatter`. `schema_files`, `record_files`, `read_frontmatter`, and `assess_schemas` read through it, so every record reader does. Remove `_parse_once`. Each file is read and parsed at most once per index, and the parsed values are read-only. Checks: `test_a_check_reads_each_schema_bound_file_once` and `test_a_rule_cannot_change_a_shared_parsed_value`.
- `index-vocabulary`: Add `Entry.vocabulary`. The glossary (`parse_record`, `shared_fields`), `discover`, `restated_values`, `readmes.declarations`, and `graph._meta` read through it. Remove `_read_fields` and `stamp`. Check: `test_a_check_parses_each_frontmatter_once_per_loader`.
- `index-documents`: Add `Entry.document` and `Entry.syntax`. `scan_file`, `Block.find`, `markdown.read` and `anchors`, and `record_maps` read documents through it, and `proof.defined` and `symbols` read Python sources through it. Remove the `interpret` and `_cached_anchors` caches. A `Document` and an `ast` tree cannot be frozen, so a test fails when a check changes one. Checks: `test_a_check_reads_each_file_once`, `test_a_check_parses_each_python_source_once`, and `test_a_rule_cannot_change_a_shared_document_or_syntax_tree`.
- `index-walk`: `Index.walk` lists each directory once per index, and `expand`, `_selected`, `record_paths`, and `markdown_files` walk through it, so `ScanTrace` takes its reasons from that one walk. Each walker keeps its own pruning, depth, symlink, and error rules over the shared listings, which an `Index.files(globs)` that merged them would not. The explain tests stay as they are and pin the output. Check: `test_a_check_walks_each_repository_once`.
- `index-schemas`: `Index.schema` loads and bundles each schema location once, and keeps the single metaschema check from `schema-check-once`. Remove `_schema_data`'s cache. Check: `test_a_check_loads_each_schema_location_once`.
- `index-query`: `ubiq query`, `load_dependency`, and its `loads` mapping keep an index per checkout, and `query.Corpus` holds it. Check: `test_query_of_all_repositories_reads_each_file_once`.

## Audit steps

The audit steps `shared-test-helpers`, `scripts-into-cli`, `split-spec-and-sync-docs`, and `criteria-without-route` moved to plan [restate-and-split](restate-and-split.md) with their issues.

An audit of commit b3d54af on 2026-12-12 read the code, the tests, the workflows, and the docs, ran the tools, and read the public Actions history. Each finding is a step below. Counts, timings, and line numbers describe that commit, so check them again before you start a step. Like the steps above, a step gets `checks:` in the pull request that starts its work, which cites the tests that prove it. The steps need no order unless a step says so, and their `requires` stay empty until the sync opens their issues. Eight steps carry `priority: P1`: `release-recipe-tag`, the two under Release and first run, `stability-page`, and the four under Records that make a record say what its proof shows (`criteria-without-route`, `status-follows-proof`, `decisions-log-state` and `adoption-board`).

### Bugs

- `malformed-record-crash`: `ubiq check`, `ubiq sync github`, and `ubiq next` stop with a traceback when a goal or plan record has a malformed nested field. Reproduced: set a criterion to `assessment: met` with no `review`, and `ubiq check` raises `KeyError: 'review'` from `goal_desired` in [sync.py](../../src/ubiq/tracking/sync.py) (line 339) instead of reporting E009. The same class: `_goal_body` indexes `criterion['support']` and `criterion['gap']`, and `.get` is called on a criterion or step that is not a mapping. `_Kind.load` converts only `RecordError`, and the adoption rule in [build.py](../../src/ubiq/build.py) catches `OSError`, `ValueError`, `MeasurementError` and `SyncError`. No criterion is `met` today, so the first person who marks one and forgets `review` gets the traceback. Step `load-data-errors` of plan [simplification](done/simplification.md) fixed the unreadable-YAML variant only. Turn `KeyError`, `TypeError` and `AttributeError` from `_Records.desired` into a `SyncError` that names the record, so the author sees the schema's E009.
- `sync-root-flag`: `ubiq sync --root DIR github ...` ignores `DIR`. `--root` is defined on both `sync` and `sync github` in [cli.py](../../src/ubiq/cli.py) (lines 1140 and 1146), and the subparser default `.` overwrites the parsed value: `parser().parse_args(['sync', '--root', '/some/repo', 'github', '--check']).root` is `'.'`. An `--apply` can therefore run against the current directory when another one was named. `ubiq sync --write github` is also accepted and ignored. Give the nested `--root` `default=argparse.SUPPRESS`, and reject `--write` together with `github`.
- `results-and-apply-errors`: Two failure paths end in a traceback. `ubiq adoption --results FILE` raises `TypeError` for `{"version": 1, "results": {}}` and `KeyError: 'feature'` for `{"version": 1, "results": [{}]}`: `load_results` in [scenarios.py](../../src/ubiq/scenarios.py) raises them, `_sync` and `cmd_next` in `sync.py` catch them, and `cmd_adoption` in `cli.py` does not. In `_sync`, `github.apply` sits in a `try`/`finally` with no `except`, so an HTTP error on a write, such as a rate-limit 403, ends as a traceback with exit 1, the same code as "findings a sync cannot fix" (found with a stub transport, not run against GitHub). Raise one `ResultsError(ValueError)` from `load_results`, catch `OSError` around `apply`, print `error:` and return 2.
- `github-paging`: `_commits` in `sync.py` reads one page of 100 commits, so a pull request with more commits loses the later `Refs #n` lines and closing keywords. The adapter has eight hand-written page loops and nine spellings of the `https://api.github.com/repos/{repo}` base URL. Add one `_paged(path)` generator and one base URL, and read commits through it.
- `release-recipe-tag`: The Release workflow cannot finish. A dispatch on 2026-12-12 with a minor bump, on dde4352, failed in the step "Prove the no-code recipe on the release source" of [release-version.yml](../../.github/workflows/release-version.yml) and tagged nothing. `check_release_docs.py --update-pin` sets `rev: v0.17.0` in the example's [.pre-commit-config.yaml](../../examples/no-code-checks/.pre-commit-config.yaml), then [check_no_code_recipe.sh](../../scripts/check_no_code_recipe.sh) runs `pre-commit run --all-files` on a copy of that example, and pre-commit cannot check out a tag that the workflow creates only in its last step (`error: pathspec 'v0.17.0' did not match any file(s) known to git`). The required check `self-adoption-proof` runs the same script on the release branch, so it would fail in the same way. Commit bbc4689 added the example to the pinned files after v0.16.1; that release passed because the example then pinned v0.13.0. The same failure reproduces in a checkout of dde4352 with the pins set to v0.17.0, and the recipe passes there when the copied config takes the ubiq hook from the checkout (its path and `HEAD` commit). Make the recipe script do that, and fail when it finds no pin to replace.

### Performance

- `symbols-once`: `load_symbols` runs twice in one `ubiq check`: once in the schema rule in `build.py` only to collect record ids, and once in `_symbol_rule` with documents. A profile of a check of this repository shows 2 calls that take about half of the run (about 5 of 10 seconds). `load_symbols` in [symbols.py](../../src/ubiq/symbols.py) also analyses every Python file, though `symbols.coverage` names three modules; whether skipping the others keeps E010 and W020 intact is not checked. Call it once with documents through one memoized `Build` method, as `Build.edges()` does, and prove it with a counting test like the record index tests.
- `check-hot-paths`: After `symbols-once`, three costs remain in a check of this repository. `Glob.matches` and `covers_dir` in [globs.py](../../src/ubiq/globs.py) build a `Path` and call `relative_to` on every test: 31,500 and 6,300 calls, about 1.1 s; a string-prefix compare gave the same result on 38,900 pairs here. Both YAML loaders (`_VocabularyLoader` in [records.py](../../src/ubiq/records.py) and `_TypedLoader` in [schemas.py](../../src/ubiq/schemas.py)) subclass the pure-Python `yaml.SafeLoader`: 475 loads, about 1 s, and `CSafeLoader` returned the same values for the 180 YAML texts here; E005 embeds the parser's message, so tests that assert it need care. Work is repeated: `_field_refs` in [scan.py](../../src/ubiq/scan.py) parses frontmatter that `Entry.vocabulary` already parsed (131 of the 475 loads), `assess_schemas` runs three times (from `schemas.py`, [coverage.py](../../src/ubiq/coverage.py) and [query.py](../../src/ubiq/query.py)), and `ubiq adoption` calls `measure` twice and parses the results file three times ([adoption.py](../../src/ubiq/adoption.py)). Compare strings in the glob, use the C loader when libyaml is present, and reuse the parsed values and the one assessment.
- `self-check-fixture`: The slowest tests run a full check of this repository in-process. Six tests each run it (about 9 s each): [test_ubiq.py](../../tests/test_ubiq.py), [test_decision_records.py](../../tests/test_decision_records.py), [test_plan_records.py](../../tests/test_plan_records.py), [test_goal_governance.py](../../tests/test_goal_governance.py), and two in [test_goal_scenarios.py](../../tests/scenarios/test_goal_scenarios.py); `test_goal_governance.py` also builds the repository in each of five parametrized cases. The 25 slowest tests take 136 of about 240 CPU-seconds, and all 25 use the live checkout. Share one session-scoped self-check and one module-scoped build across them.

### Structure

- `hoist-lazy-imports`: 75 imports sit inside functions, and an import graph with a cycle check shows that only 11 of them break a cycle. 64 can move to module level, for example `build` to `schemas` (five sites in `build.py`), `sync` to `decisions` and `advances`, and `proof` to `index`. Some comments name a cycle that does not exist ([proof.py](../../src/ubiq/proof.py), `symbols.py`). Import time is no reason: the lazily loaded modules add about 16 ms to a 0.2 s `import ubiq.cli`, apart from the imports that defer `gherkin` (about 80 ms), which stay and say why. Hoist the 64, fix the comments, and regenerate [module-map.md](../module-map.md).
- `leaf-types-module`: The 11 forced function-level imports come from five misplaced symbols. `LoadError` lives in `schemas.py`, and `files`, `scan` and `records` need it. `Diagnostic` lives in [check.py](../../src/ubiq/check.py), which imports `scan`, and `blocks` needs it. `FRONTMATTER_RE` lives in `records.py`, and `markdown` imports `records` only for it. [index.py](../../src/ubiq/index.py) imports `schemas`, `records` and `markdown` at load, though [decision 0017](../decisions/0017-one-record-index-per-run.md) says the index sits below `glossary` and `schemas`, so the modules it serves import it lazily. And [config.py](../../src/ubiq/config.py) validates `record_maps.presets`. Move `LoadError`, `Diagnostic`, `FRONTMATTER_RE` and the two YAML loaders to a leaf module, parse map presets in `config`, and correct the layering sentence in decision 0017 or the code. Do this after `hoist-lazy-imports`.
- `index-only-reads`: Decision 0017 says the index is the only way a command reads a file, and the code keeps a second path. 69 signatures take `index: Index | None` against 39 that require it, and each optional one keeps an uncached fallback (`records.py`, `globs.py`, [discovery.py](../../src/ubiq/discovery.py), `schemas.py`, `index.py`). A check reads files directly in `build.py`, [catalog.py](../../src/ubiq/catalog.py), [state_diagram.py](../../src/ubiq/state_diagram.py), [support_check.py](../../src/ubiq/support_check.py), [candidates.py](../../src/ubiq/candidates.py), [overlap.py](../../src/ubiq/overlap.py) and [readmes.py](../../src/ubiq/readmes.py), and [dependencies.py](../../src/ubiq/dependencies.py) holds an index that it does not pass on. `RecordFile.read` drops the frontmatter text, so [moves.py](../../src/ubiq/moves.py) and [decisions.py](../../src/ubiq/decisions.py) each keep a `_field_line` that reads the file again, `load_goal` reads the goal again, and seven diagnostics in `scenarios.py` point at line 1. One check reads 31 files more than once. The record index tests use a fixture with no goals, moves or adoption, so they do not see this. Require `index` on the load path, delete the fallbacks, carry the text on `RecordFile`, and delete both `_field_line` copies.
- `load-config-sections`: `load_config` in `config.py` is one function of about 200 lines with a cyclomatic complexity of 51. Edges, sync, coverage, support, fences and policies have helper parsers; glossary rules, the Spec Kit walk, catalogs, schemas, delimiters, symbols and adoption are inline. `Config.adoption` and `Config.maps` stay raw dicts, and `maps` is parsed again twice in [record_maps.py](../../src/ubiq/record_maps.py). The messages are bespoke, so a JSON Schema is not a replacement. Give each inline section a parser like the existing ones, and store parsed presets on `Config`.
- `one-fence-reader`: Fence tracking exists in four places with three grammars that disagree: [markdown.py](../../src/ubiq/markdown.py), [blocks.py](../../src/ubiq/blocks.py), [field_edits.py](../../src/ubiq/field_edits.py) and [view_edits.py](../../src/ubiq/view_edits.py). Snippets show three differences: a `~~~` fence with a backtick in its info string, a tab-indented fence, and a fence closed by a line that carries an info string. The effect today is small, because `plan_field_links` filters by the scanner's references. Step `marked-blocks` of plan [simplification](done/simplification.md) unified markers, not fences. Add one fence iterator in `markdown.py`, and use it in all four.
- `frontmatter-key-lines`: "The line of a frontmatter key" is written five to seven times: in [xref.py](../../src/ubiq/xref.py) (twice), `readmes.py`, `state_diagram.py`, `scan.py`, `schemas.py` and `catalog.py`. `value_of` in `scan.py` and `field_text` in `field_edits.py` overlap, and the second uses a third loader, `yaml.BaseLoader`. In `xref.py`, `values`, `instances` and `groups` are three copies of one recursive walker that differ only in the base case, and `pr_numbers` does the job of `step_prs` in `record_maps.py`, which lacks the bool exclusion. Add one `Entry` view that maps a key path to its line, make `values` and `groups` filters over `instances`, and have `step_prs` call `pr_numbers`.
- `module-jobs`: Some modules hold two jobs, and some jobs have several homes. `record_maps.py` holds preset parsing, views, and release inclusion through `git log`. [baseline.py](../../src/ubiq/baseline.py) holds an unrelated `Problem` type, one of three diagnostic shapes with `check.py` and `state_diagram.py`. Git subprocess calls sit outside [revision.py](../../src/ubiq/revision.py), in `coverage.py`, `field_edits.py` and `record_maps.py`. Relative-path display is written again in [writes.py](../../src/ubiq/writes.py), `baseline.py`, [related.py](../../src/ubiq/related.py), `readmes.py`, `schemas.py` and `build.py`. [advances.py](../../src/ubiq/advances.py) keeps an eighth copy of the schema-file walk that step `schema-file-walk` of plan [simplification](done/simplification.md) did not list, and it imports the private `_readable_annotations`; [cycles.py](../../src/ubiq/cycles.py) imports the private `_in_namespace`. Give git calls, path display, and the schema-file walk one owner each, and make the two private names public or move their callers.
- `proof-judgment`: The judgment "is this record proved" is spread over four modules. `sync.py` holds `_criterion_met`, `_executable_outcome`, `_executable_text`, `_review_text` and `_step_proof`, with per-kind copies in `goal_desired`, `plan_desired` and `feature_desired`. `scenarios.py` holds the proof-routing diagnostics (W011, W012, W014, W017, E019) and restates the predicate. `advances.py` takes two callbacks so that it need not import `sync`. One scenario proof has two phrasings. Add one `judge` function in `proof.py` that returns the outcome and its text, and move those diagnostics beside it.
- `sync-plan-shape`: `plan()` in `sync.py` has 14 parameters, 8 of them passed by position, and 133 lines. Five findings that behave like facts sit inline beside `FACTS`, and there are ten switches on `item.kind`, although the module docstring says a new fact changes nothing else. `Desired` has 28 fields. `_sync` has 110 lines, reads environment variables in four places, and uses six `getattr(args, ...)` calls only because eight test files build partial namespaces by hand. Pass one snapshot dataclass to `plan`, turn the inline blocks into fact functions, pass one options object, and give each output mode a function.
- `split-sync-module`: `sync.py` has 2,459 lines and splits along its own banners: types (150 lines), records to `Desired` (745), the planner (890), the GitHub adapter (350), and the command (330, of which `ubiq next` is 85). Name use across those sections is acyclic. The costs to plan for are the sidecar [sync.md](../../src/ubiq/tracking/sync.md) (34 symbol records), `symbols.coverage`, and the references to `symbol:ubiq.sync.*` in [feature.yaml](../../.ubiq/schemas/feature.yaml). Extract the adapter first and `ubiq next` second. Do this after `sync-plan-shape`.
- `cli-shared-setup`: `cli.py` repeats its setup in most handlers: 26 definitions of `--root`, 15 of `--json`, 23 calls to `Path(args.root).resolve()`, seven copies of the build, `assembly_errors` and `_report` preamble, five copies of the baseline setup, and ten `except` clauses over one error family in differing orders. Its module docstring lists 11 of the 25 commands. Use parent parsers, one helper that returns the build, and one context manager for the baseline build.
- `cli-error-contract`: Errors differ by command. The catch-all in `main` in `cli.py` prints E008 and `FAIL: 0 terms...` on stdout with exit 1 for every command, so `ubiq next`, documented as never failing, exits 1 on an invalid config, and `ubiq sync github` writes a diagnostic to the stdout that the workflow saves as the plan JSON, with the drift exit code 1 where other sync errors exit 2. `cmd_support` handles `InvalidConfig` itself, on stderr, in another format. Text-mode errors go to stdout in `graph` (unknown record), `related`, `state-diagram`, `plan` and `impact`, and to stderr in the other commands. Add one failure helper, and let `sync` and `next` map a config error themselves; keep the exit codes that [spec.md](../spec.md) pins.
- `dead-code-sweep`: Dead and stale code found by the audit. [vulture_whitelist.py](../../vulture_whitelist.py) lists `sidecar_version`, which no longer exists, and `load_data` and `require`, which vulture does not report without the entry. Five functions have only test callers: `load_glossary` ([glossary.py](../../src/ubiq/glossary.py)), `frontmatter_fields` (`records.py`), `check_integrity` ([integrity.py](../../src/ubiq/integrity.py)), `release_inclusion` (`record_maps.py`) and `skip_reason` ([support.py](../../src/ubiq/support.py)). In `sync.py`, no caller passes either argument of `desired_from_config`, `PR_FACTS` has one member, and `_fact_stack` ignores two of its four arguments. `criterion_inventory` in `adoption.py` never uses its `root`. `scripts/goal_issues.py` is a shim whose only caller is a test, nothing references `tests/run_tests.py`, and four step definitions in [test_plan_scenarios.py](../../tests/scenarios/test_plan_scenarios.py) match no feature file. Docstrings describe removed behavior: `markdown.py` describes a cache that step `index-documents` removed, [authored_mermaid.py](../../src/ubiq/authored_mermaid.py) says E019 where the code emits W015, and the code table at the top of `check.py` omits E009, E010, E017 and W010. Delete each item or move it to the tests, and correct the docstrings.
- `long-check-functions`: `structure-lint-ratchet` set the thresholds in [pyproject.toml](../../pyproject.toml) at the maxima of its day: complexity 44, 137 statements and 11 arguments. On c93757f, `load_config` is down to complexity 17, and the functions that hold the maxima belong to no step. `assess_integrity` in [integrity.py](../../src/ubiq/integrity.py) has complexity 44 and 105 statements. `scan_file` in [scan.py](../../src/ubiq/scan.py) has complexity 41 and 122 statements. `build` in `build.py`, `discover` in `discovery.py`, `select` in `query.py` and `assemble_glossary` in `records.py` have complexity 25 or 26, and `select` takes the 11 arguments. `parser` in `cli.py` has the 137 statements. Seven per-file ignores of `PLC0415` cover whole files for the 14 lazy imports that remain, so a new lazy import in one of those files passes the lint. Split the seven functions, lower the three thresholds to the new maxima, and replace each per-file ignore with a `noqa` on the import line that says why the import is lazy.
- `typed-work-records`: The sync reads goal, plan and feature records as raw mappings: [sync.py](../../src/ubiq/tracking/sync.py) has 285 key lookups and 54 uses of `Any` on c93757f. That is the source of the class that `malformed-record-crash` handles by turning a `KeyError`, `TypeError` or `AttributeError` into a `SyncError` (check how the merged fix does it before you start). `malformed-input-guard` finds the class through three commands, and its five parametrized cases are 5 of the 12 slowest tests, about 52 of the suite's CPU-seconds. Parse each record into a dataclass once when it loads, report a malformed field there, read attributes in `goal_desired`, `plan_desired` and `feature_desired`, and run the guard's field cases against the loader, with one case per command left to show the exit code. Do this after `sync-plan-shape` and `proof-judgment`.
- `configured-record-paths`: Three modules of the package name this repository's layout. `measure` in `adoption.py` counts scenario files with a glob of `docs/goals/*.feature`, and `decisions.py` and [plan_index.py](../../src/ubiq/plan_index.py) fall back to `docs/decisions` and `docs/plans` for the generated README when no record matches. `scripts-into-cli` fixes the same fault in `review_freshness.py` only. Take each path from the globs in `sync.records`, and write no index when no record matches.

### Tests and scripts

- `test-git-isolation`: The tests read the developer's git configuration. With a global `commit.gpgsign = true`, 102 tests fail across the 23 modules that use git; a rerun of [test_review_freshness.py](../../tests/test_review_freshness.py) and [test_query_repositories.py](../../tests/test_query_repositories.py) with that setting failed 28 of 45. The suite has nine `git()` helpers in five variants, and three of them pass `-c commit.gpgsign=false`. Add one autouse fixture in [conftest.py](../../tests/conftest.py) that sets `GIT_CONFIG_GLOBAL` to the null device, `GIT_CONFIG_NOSYSTEM=1`, and the author and committer variables, and one shared `git` helper.
- `repo-tests-marker`: Tests of the library and tests of this repository's own files are mixed, and some pin text. About 280 tests in 55 of 121 modules read the live checkout, and one module name says so. About 42 tests read this repository's workflows, rulesets, hook configuration or [AGENTS.md](../../AGENTS.md). Examples: [test_markdownlint_config.py](../../tests/test_markdownlint_config.py) asserts three literal lines of bash from `stack-top.yml`, [test_apply_ubiq_skill.py](../../tests/test_apply_ubiq_skill.py) requires "38" and "1,731" in a skill paragraph, `test_plan_records.py` lists the six active plan names, [test_skill_install.py](../../tests/test_skill_install.py) lists the four skill names, and [test_dogfood_diagrams.py](../../tests/test_dogfood_diagrams.py) and [test_pre_commit_config.py](../../tests/test_pre_commit_config.py) change a copied plan with a `.replace(...)` of one exact line, which does nothing without failing when that line changes. CI runs the whole suite in eight jobs (six matrix cells, `minimum-dependencies` and `package`). Mark the tests of this repository, run them in one CI job, and make the `.replace` mutations assert that they changed the text.
- `workflow-code-to-scripts`: Logic lives inside workflow YAML, where ruff and mypy do not read it. The `sync-check` job in [ci.yml](../../.github/workflows/ci.yml) has 118 lines, about 70 of them bash, and [release-version.yml](../../.github/workflows/release-version.yml) has two Python heredocs of 87 and 45 lines. The tests reach that code by pulling `run:` strings out of the YAML: [test_sync.py](../../tests/test_sync.py) slices the steps by position and evaluates an `if:` expression translated to Python, and [test_release_version.py](../../tests/test_release_version.py) rewrites the script text before running it. `sync-check` and [run_sync_scenarios.py](../../scripts/run_sync_scenarios.py) also carry shims for base revisions that lack `sync.py`, `--results`, `--ignore-derived` or the runner, which no pull request onto the current `main` can have, and one test pins such a shim. Move the logic to `scripts/sync_check.sh` and `scripts/release_version.py`, run those from the tests, and delete the shims.

### Continuous integration

- `cancel-superseded-runs`: `ci.yml`, [no-code-checks.yml](../../.github/workflows/no-code-checks.yml) and [inventory-example.yml](../../.github/workflows/inventory-example.yml) in `.github/workflows/` have no `concurrency:` key, so a push to a pull request does not cancel the run of the previous push. Of the last 100 pull request `ci` runs on 2026-12-12 (31 branches in 18.6 hours), 35 were superseded while still running, and they ran for 201 more minutes of wall time, each with about 17 jobs. Each wasted run also spends GitHub API quota (see `sync-check-quota`). Add a concurrency group per workflow and pull request, with `cancel-in-progress` for `pull_request` events only.
- `sync-check-quota`: `sync-check` is the main source of failed CI, and most of it is the API rate limit. Of the last 100 `ci.yml` runs on 2026-12-12, 30 failed or were cancelled; `sync-check` failed in 26 and hit its 10-minute timeout in 2, and in 24 it was the only bad job. 22 of 38 saved failure logs say `HTTP Error 403: GitHub API rate limit: 0 of 5000 requests left`. Each push makes four to six full read passes over GitHub (57 to 92 s each) and runs `run_sync_scenarios.py` three times in `ci.yml` (112 to 181 s each) and once more in the `github-sync` apply job. `sync-preview` takes 195 to 293 s and one read pass, and it can never fail (`continue-on-error` and `|| true`), while `sync-check` prints the same pending list. The retry at the end of `sync-check` reads the base again after any failure, so a rate-limit failure adds two passes. Fold the preview into `sync-check`, cache the base results and the base drift by base commit, do not retry after a rate-limit error, and raise the timeout (a normal run takes 385 to 486 s).
- `sync-apply-queue`: The `apply` job of [github-sync.yml](../../.github/workflows/github-sync.yml) runs on every pull request event and every push to `main`, in one concurrency group with `queue: max`, and each run runs the goal scenarios again (626 tests, about 100 s). On 2026-12-12 the last 100 completed runs took a median of 4.9 minutes and a 90th percentile of 36.9 minutes from start to finish, the longest took 55.7 minutes, and 16 runs were waiting at one time. A burst of pull request events needs one sync of the records on `main`, not one per event. Reuse the scenario results for an unchanged `main` commit, and collapse the waiting runs that pull request events queued for the same `main` commit.
- `edited-skips-sync`: [github-sync.yml](../../.github/workflows/github-sync.yml) runs on the `edited` event of a pull request, so a change of its title or body runs the stack gate and, at the top of a stack, a full `apply` of `main`, 100 to 300 reads of the hourly quota that `sync-check` shares. Of the 500 pull request runs of that workflow from 2026-12-12 03:06 to 2026-12-14 03:06 UTC, about 30 were `edited` events, and 10 of the 16 that could be matched to their run synced `main`. `ci.yml` does not run on `edited`, and `pr-title.yml` must, because it checks the title. A title or body changes no record; a new base is also an `edited` event and can change what the pull request closes, so it still syncs. The `in review` labels that a body's closing keywords set are derived and wait for the next sync. Skip the stack gate and `apply` on `edited` unless the base changed.
- `sync-check-shared-reads`: `sync-check` reads GitHub in full twice per run, once for the base's drift and once for the head's, and twice more when the head check fails. One `--check` of this repository on 2026-12-14 made 326 GET requests and took 88 s. The base drift is cached by base commit, but in 6 of 6 sampled successful runs the base scenarios ran again (157 to 252 s), so the cache did not hit: `actions/cache` restores only what the pull request's own ref or its base branch saved, and no run on `main` saves that key. A cached drift would also go stale, because it depends on GitHub as well as the commit. Let the two checks of one job share their reads through a file (`UBIQ_GITHUB_READS`), so the head's check and the re-read read nothing again and both compare against one state of GitHub, and cache only the base's scenario results.
- `check-skips-proof-comments`: with the scenario results that `sync-check` passes, most records are proved, and the sync reads the comments of each of their closed issues to see whether the proof comment is there (`confirmable`). One `--check --ref HEAD --ignore-derived --results` of this repository on 2026-12-14 made 374 GET requests in 111 s, one after another with no pause, and 184 of them were `GET issues/<n>/comments` (42 s); 169 of those were for such issues. A missing proof comment is a `comment` action, and `drift` drops that action from a check with `--ignore-derived`, which is the check that `sync-check` and the scheduled drift job run, so the reads decide nothing there. Skip them in that check. Replaying the recorded reads through the check before and after gives the same output, byte for byte, with 205 requests instead of 374.
- `snapshot-skips-closed-links`: the snapshot reads the blocked-by links of every issue whose summary counts any (`_with_links`), open or closed. In the same check of this repository on 2026-12-14, 50 of the 374 GET requests were `GET issues/<n>/dependencies/blocked_by` (17.9 s), and 32 of those (about 11 s) were for closed issues. `_fact_requires` is the only reader of the links, it compares the links of open issues only, and the sync never reopens an issue, so the links of a closed issue decide nothing in a check, a dry run, an apply or `--record-prs`. Skip that read for a closed issue. Replaying the recorded reads through the check before and after gives the same output, byte for byte, with 173 requests instead of 205, and with 342 instead of 374 for a check without `--ignore-derived`.
- `sync-check-named-pr`: `sync-check` fails only on a finding that the head has and the base lacks. A finding that names an open pull request in `pr` or `prs`, such as `restarted-step`, `stack` or `step-pr`, already shows on the base while that pull request is open, so the pull request that causes it or has to fix it passes, and only the scheduled drift job and the push runs on `main` report it. Fail a pull request's check on such a finding when it names that pull request or a layer below it in its stack, even when the base has it too.
- `apply-reports-errors`: on a pull request run, the "Create and close issues" step of [github-sync.yml](../../.github/workflows/github-sync.yml) turns every nonzero exit of `ubiq sync github --apply` into exit 0 with the notice that findings come from `main`. That is true for status 1, but status 2 (a read or write error such as a rate-limit 403, or "apply stopped after N actions") and a crash are not findings, so the run reported success and a notice that blamed `main`'s drift. Keep the exit 0 for the pull request, but give any status other than 1 an `::error` annotation that names the status and says the sync did not complete. Runs on `main` still fail.
- `github-etags`: a GET with `If-None-Match` that GitHub answers with 304 does not count against the rate limit, and most of the 326 reads of one `--check` return what they returned on the previous pass. With `UBIQ_GITHUB_ETAGS` set, `ubiq sync github` keeps each reply and its ETag in a gzipped file (about 1.2 MB for the 16.9 MB of one pass) and sends the ETag back on the next read of the URL; the `apply`, `drift` and `sync-check` jobs keep the file in `actions/cache`. A cache is restored only from the run's own ref or the default branch, so the `apply` run on `main` and the nightly `drift` run save it, named by its content, and pull request runs only restore it. A kept body is never used without a 304, a write never uses it, and a corrupt or missing file means plain requests.
- `merged-from-closed-list`: a `--check` of this repository makes 342 reads on 2026-12-14, and 149 of them are `GET pulls/<n>`: `GitHub.merged_pulls` reads each pull request that an open plan step lists in `pr` to see whether it merged, and into what base. The sync reads the 300 most recently updated closed pull requests in the same pass (`closed_pulls`), and they carry the same two facts. 136 of the 149 numbers are in that list, so read the list first and use it for them: 206 reads remain, and the output of `--check` on the same recorded reads is byte for byte the same. The 37 reads of a pull request's commits and the 69 `compare` reads stay: the commits answer 304 under `github-etags` while the pull request is unchanged, and a `compare` answer changes whenever `main` moves.
- `compare-reads-used`: `GitHub.closed_pulls` reads `GET compare/<default>...<sha>` for each merged stacked pull request that names an issue or whose base landed, to learn whether its head is on the trunk (`reachable`). One `--check --ref HEAD --ignore-derived --results` of this repository on 2026-12-14 made 71 of them among its 372 reads (20.5 s of 110 s). The reply names the trunk's newest commit, so `github-etags` saves them only until the next push to `main`. The plan reads `reachable` in two places: `_landing_findings`, for a pull request that closes an issue still open (`pr-landed`) or whose base landed and that nothing re-lands (`stranded`), and `landed.landed` in `_restarted_steps`, for one that covers a landed step which an open pull request works on and whose `pr` does not list it. Of the 71, 47 closed only issues that are closed, on a base that did not land, and one was re-landed; none of those covered such a step, so their answer changed nothing. Read only what one of those two uses (`reachable_used`), and in `--record-prs` only what covers a step it would fill. Replaying the recorded reads through a check, with and without `--ignore-derived`, and through a dry run gives the same stdout and stderr, byte for byte, with 324 requests instead of 372 and 23 `compare` reads instead of 71; by the recorded time of each request that is 96 s instead of 110 s. `ubiq next` still reads all of them.
- `concurrent-reads`: the sync makes its GET requests one after another, each on a new connection, with no pause between them (`GitHub.pause` spaces only the writes). One `--check --ref HEAD --ignore-derived --results` of this repository on 2026-12-14, after `compare-reads-used`, made 327 requests in 99.0 s, about 0.3 s each, and 314 of them cost one request per issue or pull request: 183 `issues/<n>/comments`, 50 `blocked_by`, 49 `pulls/<n>/commits`, 23 `compare` and 9 `sub_issues`. Run those through a pool of threads (`GitHub._each`), 4 at a time by default: the same run then made the same 327 requests in 32.5 s and printed the same stdout and stderr. GitHub asks clients to make requests one after another and answers a burst with a secondary rate limit, so the pool is small, `UBIQ_GITHUB_WORKERS` sets its size from 1 to 8, and 1 reads serially as before. The results keep the order of the items, whatever order the replies arrive in: replaying the recorded reads with a random delay on each gives the same output at 1, 2, 4 and 8 workers. Lists and writes still go one at a time. `SharedReads` reads a URL that two threads ask for once, and `ETagReads` changes its state under a lock. A read that fails stops the items after it, and the error raised is that of the first item that failed, so a rate-limit refusal is still final and printed once; up to 3 reads that were under way may finish after it. The tests read serially unless they set the size.
- `required-checks-review`: [main-required-checks.json](../../.github/rulesets/main-required-checks.json) required 14 checks and omitted `markdownlint`, `cited-test-edits` and `cited-checks-fail-on-base`, so a failure of one of them did not block a merge. It requires all three, 17 checks in all. The owner decided that `sync-check` and `decision-gate` stay advisory: a failure shows on the pull request and blocks nothing. `test_adoption_workflow.py` asserts the required list, that the three jobs report on every pull request, and that the two advisory checks are not required; `test_markdownlint_config.py` asserts that a lint finding fails the `markdownlint` job.
- `macos-test-timeout`: The required `test (macos-15-intel, 3.14)` cell was cancelled at its 10-minute timeout in 2 of the last 100 runs; its pytest step takes 204 to 404 s in a normal run. Raise the timeout or run that cell without the tests of this repository. This was the second half of `required-checks-review`, which pull request 714 did not touch.
- `toolchain-deadlines`: CI logs show two deadlines. setuptools warns that `project.license` as a table is deprecated and that builds stop being supported after 2027-02-18; [pyproject.toml](../../pyproject.toml) has `license = { text = "MIT" }` and `setuptools>=68`. Every job warns that Node.js 20 actions are forced onto Node.js 24 (`actions/checkout@v4`, `actions/setup-node@v4`, `actions/setup-python@v5`). Actions are pinned by major tag in 42 places, while downloaded binaries are pinned by checksum, and no updater is configured. Write `license = "MIT"` with the setuptools version that reads it, move to the current action versions, and pin them by commit with an updater.
- `local-checks-match-ci`: The commands in `AGENTS.md` differ from CI. The "Before you finish" list omits `python scripts/module_map.py --check`, `ubiq maps`, and actionlint, which `ci.yml` runs. No `[tool.pytest.ini_options]` exists, so CI passes `tests/` and `-W error::pytest.PytestUnknownMarkWarning` by hand and the `AGENTS.md` command has neither. `pyproject.toml` pins `pre-commit==4.6.0` and [check_no_code_recipe.sh](../../scripts/check_no_code_recipe.sh) pins `4.7.0`; that script also runs `pip install "$root"` into the ambient interpreter, which replaces the editable install, and `ci.yml` reinstalls afterwards. [.pre-commit-config.yaml](../../.pre-commit-config.yaml) has no ruff, mypy, vulture or module-map hook. Put the pytest options in `pyproject.toml`, make the `AGENTS.md` list match the `quality` job, and make the recipe script install into its own environment.
- `lint-type-scope`: The lint and type settings are implicit. `pyproject.toml` has no `[tool.ruff]` section, so the rule set is whatever the pinned ruff version enables by default, and `ruff check src tests` skips `scripts/`, `.codex/hooks/` and `vulture_whitelist.py`. mypy checks `src/ubiq` only, with `check_untyped_defs`; `--disallow-untyped-defs` reports 127 errors in 29 files. The package ships no `py.typed`. `ruff format --check` would reformat 188 of 304 files, so formatting is not enforced. State the ruff rule selection, add the scripts and hooks to the lint paths, add `py.typed`, and decide whether to adopt the formatter. The cited tests prove the first three; the formatter is the owner's decision, and adopting it is a step of its own.
- `commit-author-check`: `AGENTS.md` says to author commits as the user and to add no AI co-author trailer, and no check reads a commit. Since that rule landed in 2e61971 on 2026-12-05, 82 of the 269 non-merge commits on `main` have the author name `Claude`, and 4 carry an AI `Co-Authored-By` line. Add a pull request check beside [check_pr_title.py](../../scripts/check_pr_title.py) that fails on a commit whose author or trailer names an agent, or change the rule to what the repository accepts.

### Documentation

- `spec-stale-statements`: `spec.md` states things the repository contradicts. It says the goal and feature schemas carry an exact copy of the tracking fields in `$defs.tracking` because a schema cannot reference another file; [goal.yaml](../../.ubiq/schemas/goal.yaml) and `feature.yaml` use `$ref: tracking.yaml#/...`. W012, which is 18 of the 37 warnings of a check of this repository, has no entry in the Diagnostics list. The spec says frontmatter-tracking and no-code-dogfood "are the records here" (there are 11 plans), names two of the three symbol records, and says "Following decision 0006", which decision 0020 superseded. The Diagnostics list is out of numeric order; step `diagnostic-table` of plan [no-code-spec-views](no-code-spec-views.md) would generate it. Correct those statements and add the W012 entry.
- `guide-stale-sections`: [guide.md](../guide.md) has stale and repeated sections. Its Roadmap lists a code-symbol map as a later option, though symbol records are shipped, and names a focus that differs from [docs/goals/README.md](../goals/README.md). It says apply-ubiq includes three shared procedures above a generated block that shows five. The guide and [README.md](../../README.md) promise a full command reference, and the command block covers 14 of the 25 subcommands: it omits `query`, `sync`, `new`, `related`, `maps`, `adoption`, `decisions`, `support`, `state-diagram`, `schema-diagram` and `init`. One section repeats the README quick start with a different install command, and the contributor section repeats the `AGENTS.md` checks with different commands. Its flowchart puts domain modeling before the first check, the reverse of [apply-ubiq](../../skills/apply-ubiq/SKILL.md). Delete the Roadmap and the second quick start, fix the count, complete or generate the command reference, and link to `AGENTS.md` for the contributor checks.
- `goals-readme-trim`: `docs/goals/README.md` is a second, partly stale home for the sync and assessment rules. Its "Criterion issues" section restates the goal behavior section of `github-sync.md` and omits `closed-unproved` drift. Its assessment section never mentions `checks:`, which 11 criteria use. Its table omits `self-adoption-goal`. It says "The last three goals set the direction", and one of those is `done`. Its "Acceptance continuity" section only describes a past rename, and [github-preview.md](../goals/github-preview.md) still says "the five goals". Its rule "at most one plan `active` per goal" cannot be checked, because a plan has no `goal` field and 15 of 147 steps set `advances`. Cut the README to the index and the work-in-progress rule, link to `docs/github-sync.md`, and remove or move the two historical passages.
- `fact-homes-refresh`: [fact-homes.md](../policies/fact-homes.md) is stale in three places. It cites "the define, connect, check flow in the README" as the acceptable hand-drawn diagram, and `README.md` has no diagram. It says "Until #59 adds generated Mermaid"; that issue is closed, and W009, W015 and W016 check diagrams. Its "What is checked today" section predates those checks. It opens with an amendment for decision 0008, which is not built. The glossary has the same kind of statement: [registry.md](../../glossary/registry.md) describes a `ubiq export schema` command that does not exist. Rewrite those passages to what is checked today, move the amendment to a closing note, and reword the glossary definitions that describe unbuilt commands.
- `one-home-for-repeated-facts`: Several facts have more than one home. The proof routes (cited tests, scenarios, and a review with `untestable`) are explained in `github-sync.md` (three places), [features.md](../features.md), [docs/decisions/README.md](../decisions/README.md), `docs/goals/README.md` and `add-work.md`. The decision fields are in [decision.yaml](../../.ubiq/schemas/decision.yaml), `spec.md` and `docs/decisions/README.md`, and the plan fields are in [plan.yaml](../../.ubiq/schemas/plan.yaml) and `spec.md`. The `review` object is defined in [tracking.yaml](../../.ubiq/schemas/tracking.yaml), which calls itself the one home, and again in `plan.yaml` and `goal.yaml`. The diagnostics are listed in `spec.md`, the docstring of `check.py`, [schema-validation.md](../../skills/apply-ubiq/references/schema-validation.md), and the feature records' `codes`. `features.md` keeps a list of features by hand that names 26 of 32. Keep each fact in the home that a check reads, generate the field tables with `ubiq diagram schema --format table`, reference `tracking.yaml` for `review`, and replace the other copies with links.
- `stability-page`: No page says what is stable. Nothing separates the core linker from schema validation, the GitHub sync, and the compiler design that decisions 0007 to 0014 accept and no code builds. `ubiq --help` lists 25 commands in one flat list, including ones that serve this repository (`doctor`, `decisions`, `adoption`, `support`). [checkable-prose.md](../checkable-prose.md) has a State column that does the job, and it is marked as a draft the owner has not reviewed and is linked only from `AGENTS.md`. The first section of `guide.md` sends a reader to an internal plan and a decision, and three of the five directories under `examples/` are throwaway prototypes beside two examples for users. Review `checkable-prose.md` and link it from `README.md`, group the commands in `--help`, and move the prototypes under `docs/research/`.
- `reachable-indexes`: Some records cannot be reached from `README.md` by relative links. The generated list in `docs/decisions/README.md` uses `[[decision:...]]`, which GitHub does not open, as `AGENTS.md` says. No relative-link path reaches decision 0017 or the plans no-code-spec-views, simplification and simplification-2, and `checkable-prose.md` and `module-map.md` are reachable only from `AGENTS.md`. The tree in `README.md` lists three of the five files in `skills/references/`. Make `ubiq decisions` write relative links, and add a generated index of plans.

### Records

- `record-index-proof`: Step `record-index` of this plan (#437) has no `requires` and no `checks`, so no run can close its issue. The plan says it is proved when its seven steps are, all seven are proved, and `unreferenced-symbols`, which requires it, has landed. Give `record-index` a route to proof, either `requires` on its seven steps with a test that the sync treats such a step as proved, or `status: done` with a review.
- `status-follows-proof`: The `status` of several records contradicts their proof. A proof run on b3d54af (`run_sync_scenarios.py`, then `ubiq next --results`) shows plan schema-authoring `proposed` with 3 of 3 steps proved, no-code-spec-views `proposed` with 7 of 8, no-code-dogfood `proposed` with 11 of 21, and feature-interactions `proposed` with 3 of 5; two of those plans say in prose that a proposed plan mirrors nothing. [work-tracking-goal.md](../goals/work-tracking-goal.md) is `proposed` while its P1 plan is active with 35 of 36 steps proved. [human-agent-readability-goal.md](../goals/human-agent-readability-goal.md) says seven times that the goal is proposed and no work on it is scheduled, while AC8 to AC11 carry a priority and open issues. Set each status to what the proof shows, say what `proposed` means for a goal, and consider a warning for a proposed plan whose steps are proved.
- `decisions-log-state`: The decision log misstates its state. Decision 0021 is `proposed`, and it shipped in merged pull request 514 and `spec.md` cites it as the rule in three places. `docs/decisions/README.md` says decisions are numbered in the order they were accepted; 0020 was accepted before 0018 and 0019. Decisions 0007 to 0014 are `accepted`, and no goal criterion or plan step builds them; only the draft `checkable-prose.md` says "not built", for two of them. Accept or revert 0021 in its own pull request, fix the numbering sentence, and show in the generated list whether a decision is built.
- `gap-fields`: Many `gap:` values are a changelog, boilerplate, or stale. The gap of AC6 in `work-tracking-goal.md` has 1,303 characters with dates and pull request numbers, and one in `human-agent-readability-goal.md` has 1,007. Twelve deferred gaps are identical except for the issue number. The gap of AC1 in [quick-adoption-goal.md](../goals/quick-adoption-goal.md) says glossary rules cannot take a term from a file name, and `spec.md` documents `term_from: stem`. All 47 unassessed criteria carry an empty `support: []`. Keep a gap to one sentence about what is missing, move history to the pull request, derive the text of a deferred gap, and make `support` optional when it is empty.
- `governance-example`: The goal-governance example is a second model that costs an edit for every new record. [goal-governance.yaml](../../.ubiq/knowledge/goal-governance.yaml) models 2 goals and 2 policies by hand, and its schema [goal-governance.yaml](../../.ubiq/schemas/goal-governance.yaml) (242 lines) carries more than 100 `exclude` entries, one for each other record, so each new goal, plan or decision adds lines there. That is why `ubiq query --kind goal` returns 2 of the 13 goals and nothing for plans, features or decisions, and [query.md](../query.md) calls the example removable. [query-baseline.md](../research/query-baseline.md) is a note about v0.10.0. Let `ubiq query` read schema-bound frontmatter, or move the example under `examples/`, and move the baseline note to `docs/research/`.
- `warning-noise`: Of the 37 warnings of a check of b3d54af, 19 come from two rules that mostly report structure, not a defect. W017 fires 12 times, each for a step that has not started: the plans say a step gets `checks:` in the pull request that starts it, and E020 forbids citing a test that does not exist, so a planned step always warns, and [test_unrouted_steps.py](../../tests/test_unrouted_steps.py) pins the list (this section adds to it). W018 fires 7 times: `trunk: main` is required and the same in all 11 plans, `symbols.*.form: bound` is the same in all 54 symbols, and the other five are opt-out flags or coincidences. Make `trunk` and `form` optional with defaults, and exempt a step that has not started and a boolean that holds its default from the two warnings.
- `default-departures`: `warning-noise` exempted a boolean that holds its schema `default`, but three of the W018 fields left on `main` are the other case: a value that departs from the default while other records omit the field. `closes: false` is set in 22 decisions and omitted, so `true`, in 16; `accept_on_merge: true` and `disable-model-invocation: true` are set in a few records and omitted, so `false`, in the rest. Each record that omits the field takes the default, so the field has two values. Exempt a value that departs from the schema `default` while a record omits the field, and give `disable-model-invocation` its `default: false` in [skill.yaml](../../.ubiq/schemas/skill.yaml).
- `constant-fields-decision`: Accept or reject [decision 0051](../decisions/0051-constant-fields.md), which lets W018 skip a field that fewer than `constant_fields.min_records` records set (3 by default) and a field whose schema says why it has one value with `x-ubiq-constant`, and removes the test allowlist `CONSTANT_FIELDS`. A decision is a judgment, so the step is done with a `review` when the owner accepts it.
- `constant-fields`: Build decision 0051: the `constant_fields.min_records` setting, the `x-ubiq-constant` annotation and its stale report, and a repository test that asserts no W018 in place of `CONSTANT_FIELDS`. Fix or annotate each field that W018 reports on `main`.
- `record-hygiene`: Small inconsistencies in the records. [state-machine.yaml](../../.ubiq/schemas/state-machine.yaml) is bound to nothing in [ubiq.yaml](../../ubiq.yaml), and only tests use it. Three overlays of four lines (`.ubiq/overlays/feature-*.md`) exist only to set `readme:` on files that this repository owns. Plans frontmatter-tracking and decision-queue share `issue: 118`. Two feature records set `status: shipped` while 29 rely on the default. `pr` is an integer in some records and a list in others. `work-tracking-goal.md` lists AC10 before AC9. Bind or remove the unused schema, set `readme:` in the feature records, give decision-queue its own issue, and make the remaining fields consistent.
- `adoption-board`: [adoption.md](../adoption.md), which `README.md` sends a reader to, is stale and reads as if ubiq does not use six of its features. `ubiq adoption` prints a diff for 10 of its 31 rows (for example 207 to 393 cited tests and 16 to 22 decision records), because `ubiq check` flags a changed status and not a changed count. Six shipped features show "unknown" and "No use observed" (feature-planning, mermaid-accessibility, met-at-backfill, no-code-checks, overlap, step-pr-drift), though the `done` self-adoption goal proves each one with a scenario. Show the proof in the board or say what "unknown" means, and regenerate the counts in the pre-commit hook as the record maps are.
- `audit-closeout`: The plan has no step that ends it. The audit's numbers describe b3d54af and have moved: on c93757f a check of this repository takes 4.5 s where it took about 10 s, prints 23 warnings where it printed 37, and the suite passes in 68 s of wall time with xdist. Eight steps of the audit have no pull request yet. When every other step is proved or moved, measure the check time, the suite time, the warning count and the lint thresholds again and state them here beside the audit's numbers, move each step that has not started to a successor plan with `moved_from`, as this plan took `record-index`, and set `status: done`. This step lands last.

### Release and first run

- `pinned-docs-match-release`: The docs on `main` pin a release that lacks commands they describe. `main` is 848 commits ahead of v0.16.1, which was released on 2026-11-30 after 18 releases in nine days, and that tag's CLI has no `maps`, `new`, `next`, `doctor`, `related`, `state-diagram` or `schema-diagram`. [track-work](../../skills/track-work/SKILL.md) tells the reader to run `ubiq new`, `guide.md` lists `ubiq next` and `ubiq doctor`, and the header of [.pre-commit-hooks.yaml](../../.pre-commit-hooks.yaml) shows `rev: v0.16.1` with the hook id `ubiq-maps`, which that tag's hook file does not define. `README.md` pins the CLI to v0.16.1 and offers the skills from this checkout, so a reader gets a CLI older than the skills. Extend `check_release_docs.py` so that a doc that pins a tag cannot name a subcommand or hook id the tag lacks, and release; `AGENTS.md` leaves the version to the release workflow.
- `first-run-finding`: The first run on a fresh repository says nothing about that repository. In a new repository with a README and one doc, `ubiq init` takes 0.3 s, and the first `ubiq check` prints one diagnostic: `W001 orphan term 'core:glossary record'`, for the example record that `init` wrote. `ubiq candidates` reports 0 candidates when two docs mark the single word `order` in backticks, because the default `code` shape in [candidates.py](../../src/ubiq/candidates.py) counts only hyphenated identifiers such as `line-item`, and the `bold` shape is opt-in. The quick start in `README.md` does not mention the warning. Do not warn about the scaffold record, or do not write it, and have `init` print the candidate terms it found or say why none qualified, so the first run ends with a finding about the user's own files.

### Guards

A step above is proved by the tests it cites, and those tests cover that one finding. Each step here adds a check for a class of finding, so that the next instance fails a check before an audit has to find it. Two classes already have their guard in a step above: `symbols-once` adds a counting test, and `test-git-isolation` adds the fixture.

- `malformed-input-guard`: The audit found `malformed-record-crash` and `results-and-apply-errors` by hand, one field at a time. One test can find the class. For each record kind that a command loads through a schema in `.ubiq/schemas/` (goal, plan, feature, decision), start from a valid record, then drop, blank and retype each field in turn, and run `ubiq check`, `ubiq next`, and `ubiq sync github --check` with a stub transport; do the same for the results file of `--results`. The test asserts that no exception leaves `main` in [cli.py](../../src/ubiq/cli.py) and that the exit code is one that [spec.md](../spec.md) names. The suite has no property-testing library, so the cases come from the schema. On 27dd8ba a criterion with `assessment: met` and no `review` still fails it. Add the test with `malformed-record-crash`.
- `cli-parser-guard`: `sync-root-flag` is one instance of a class: an option defined on a parser and again on its subparser, where the inner default overwrites the parsed value. One test can walk the tree that `parser()` in [cli.py](../../src/ubiq/cli.py) builds (25 subcommands, and `github` under `sync`) and assert that no option is defined at two levels unless the inner default is `argparse.SUPPRESS`. The same walk yields the list of subcommands, which nothing compares with the docs today: the module docstring of `cli.py` lists 11 of the 25. Add the walk as a test, and have it fail when a subcommand is missing from the command reference that `generated-reference-blocks` writes.
- `structure-lint-ratchet`: No lint rule limits the shapes that the Structure steps undo. With the pinned ruff 0.17.6 and its default thresholds, `ruff check src --select PLC0415,PLR0913,C901,PLR0915` reports 178 findings on 27dd8ba: 79 imports inside functions, 57 functions over complexity 10, 26 with more than five arguments, and 16 with more than 50 statements. [pyproject.toml](../../pyproject.toml) has no `[tool.ruff]` section, so none of the four rules is on (see `lint-type-scope`). Select the four rules, record today's findings as per-file ignores or as thresholds set at today's maximum, and lower them as `hoist-lazy-imports`, `sync-plan-shape` and `load-config-sections` land, so that a new lazy import or long function fails the lint.
- `generated-reference-blocks`: A hand-written list of things that the code or the records already list goes stale. The command block in [guide.md](../guide.md) covers 14 of the 25 subcommands, the docstring of `cli.py` lists 11, the hand-written record list in [features.md](../features.md) links 26 of the 32 feature records, and the Diagnostics list in `spec.md` has no entry for W012 (`guide-stale-sections`, `one-home-for-repeated-facts`, `spec-stale-statements`). A test that pins the text is the wrong guard, because it fails on every edit (`repo-tests-marker`). The guard this repository already uses is a marked block that a command writes and a check compares, as `ubiq maps` and `ubiq decisions` do. Step `diagnostic-table` of plan [no-code-spec-views](no-code-spec-views.md) does that for the diagnostics. Generate the command reference from `parser()` and the feature list from the feature records in the same way, so that a new subcommand or feature fails the check until the block is written again.
- `status-proof-warnings`: No check reports a record whose `status` contradicts its proof. `status-follows-proof` and `decisions-log-state` list the cases that the audit found by reading: four `proposed` plans with most of their steps proved, a `proposed` goal whose plan is active, and decision 0021, which is `proposed` while `spec.md` cites it as the rule. Report each of the three cases as a warning in the command that can see it: `ubiq check` where the records alone show it, and the notes of `ubiq next --results` and the sync where it needs the proof results. Do this after `status-follows-proof`, so that the new warnings start at zero.
- `ci-health-flag`: The Continuous integration findings came from reading the Actions history by hand on 2026-12-12: 30 of the last 100 `ci` runs failed or were cancelled, the `apply` job took 36.9 minutes at the 90th percentile, and `main` was 848 commits past the last release (`sync-check-quota`, `sync-apply-queue`, `pinned-docs-match-release`). No test can see these numbers, and no job reads them: the only scheduled trigger is the sync in [github-sync.yml](../../.github/workflows/github-sync.yml). Add a scheduled job that reads the Actions and releases APIs, writes the failure rate, the run times, the number of waiting runs, and the commits and days since the last release to its summary, and fails when one of them passes a threshold that the workflow states. The failed run is the flag; the job writes no issue.
- `release-dry-run`: Nothing runs the steps of the Release workflow between releases. The break in `release-recipe-tag` came in 57 commits after v0.16.1 and showed only at the next dispatch, when `main` was 860 commits past that tag. [test_release_version.py](../../tests/test_release_version.py) tests the version script and the pin update on fixture repositories, and no test runs the recipe after the pin update. Add a job that runs the version, pin, validation and recipe steps for the next tag without the push, on pull requests that change the workflow, the recipe script, or a pinned file. `workflow-code-to-scripts` moves that logic into scripts, which makes the job one call.

## Audit of 2026-12-14

A second audit read every module of `src/ubiq` and the scripts on commit 86d176f, and looked for concepts that the code states in more than one place. Vulture reports nothing and a clone search reports one clone, so reading found each step below. The audit was checked again on commit 3df995ef: one finding was already done there and is not a step, and the steps say what changed. Unless a step says so, it changes no behavior, and the suite stays green without an edit to an assertion. A step gets `checks:` in the pull request that starts its work, and each cited test fails on `main`.

The steps land in small pull requests, one for each group below: Scripts and commands; Maps and query; Check, with its two behavior fixes on top; and Sync. `index-carries-config` is left for its own pull request after the others land, because it changes how cited tests call the code; the functions that those tests call are left for `index-carries-config-cited`, which acknowledges each edit with an `edits:` entry.

Dropped: the audit also found that `diagram` in [record_maps.py](../../src/ubiq/record_maps.py) spelled each arrow label in a condition ladder and that `RELATIONS` in [view_edits.py](../../src/ubiq/view_edits.py) held the inverse by hand. `main` now keeps one `ARROWS` table and derives `RELATIONS` from it, so that step is done. Its remainder is `candidate-data`.

### Scripts and commands

- `release-wait-shared`: `wait_for_checks` in [release_version.py](../../scripts/release_version.py) copies `required_checks`, `latest` and `wait_for_checks` from [push_after_checks.py](../../scripts/push_after_checks.py), about 35 lines. Keep one copy, and give it the time limit, the poll interval and the failure prefix as arguments.
- `adoption-measure-once`: `cmd_adoption` in [cli.py](../../src/ubiq/cli.py) calls `measure(built)` a second time when `--results` or `--since` is set. The second report differs only in fields that `render` in [adoption.py](../../src/ubiq/adoption.py) does not read. Render the first report.

### Maps and query

- `candidate-data`: `CARRIED` in `view_edits.py` restates the `field` of each entry of `record_maps.ARROWS`, and `_record_data` reads a record again that `candidates` already loaded. Carry the owner's data on `Candidate`, and read the field from `ARROWS`.
- `candidate-state`: `cmd_maps` in `cli.py`, `check` in `record_maps.py`, and `_regenerate` in `view_edits.py` each decide whether a candidate is unselectable, empty, missing, prospective, stale or current. Decide it once, as a property of `Candidate`. Keep each message as it is.
- `query-filters`: `select` and `select_repositories` in [query.py](../../src/ubiq/query.py) repeat the same resolve, match, direction, status and envelope code. Six filters pass by keyword through `cmd_query`, `_query_repositories`, `select`, `_resolve` and `_follow`. `_query_repositories` in `cli.py` is 64 lines of query logic and calls the private `query._repository`. Put the filters in one dataclass, share the tail, and move `_query_repositories` into `query.py`.

### Check

- `unreachable-branches`: Code that cannot run or that no code reads. `_unreferenced` in [symbols.py](../../src/ubiq/symbols.py) takes `modules` and never reads it. `Delimiter.qualified` in [scan.py](../../src/ubiq/scan.py) is always set, so its test for `None` is dead. The `interpret` fallback in `restated_values` in [check.py](../../src/ubiq/check.py) cannot run. `_tolerant_declarations` in [scenarios.py](../../src/ubiq/scenarios.py) returns a list that is always empty. `run_checks` compiles patterns that are compiled. `_diag` in [support_check.py](../../src/ubiq/support_check.py) is `Diagnostic` under another name. `render` in [state_diagram.py](../../src/ubiq/state_diagram.py) parses the facts again and raises a problem that both callers excluded. The audit's finding in `pytest_plugin.py` is gone on `main`.
- `delimiter-parsed-once`: `_delimiters` in [config.py](../../src/ubiq/config.py) validates a delimiter, and `compile_delimiter` in `scan.py` reads the same mapping again with its own defaults and an error that cannot occur. Pass the validated values.
- `config-validation-helpers`: `config.py` validates each section by hand: tests for a mapping beside calls of `_known`, identical loops over the entries of a list, and tests of a choice and of a boolean in three wordings. `presets` raises `ValueError` and `TypeError` for `load_config` to convert, and its test for an unknown key has no hint. Add helpers for a mapping, the entries of a list, a choice and a flag, and state each default once. Keep every message that a test or [spec.md](../spec.md) states.
- `lenient-vocabulary`: `lenient` passes through the readers in [records.py](../../src/ubiq/records.py), `scan.py`, `check.py` and the authored-block checks, and the callers disagree: the scan passes `cfg.lenient`, and [graph.py](../../src/ubiq/graph.py) uses the strict default in two places and forces `True` in a third. Add one accessor on the index that chooses by `cfg.lenient`. `discovery.py` reads strictly on purpose, so keep that. This step changes behavior: a graph in a lenient repository reads the vocabulary as the scan does.
- `scan-errors-always-kept`: `assess_schemas` in [schemas.py](../../src/ubiq/schemas.py) takes `retain_scan_errors`. Only the check passes `False`, and then one schema pattern that cannot be scanned ends the command with one E005. Always keep the errors, and remove the flag and the mapping of assessments by flag on `Index`. This step changes behavior: the check reports that E005 beside the other diagnostics.
- `index-carries-config`: About 30 functions take `cfg` or `root` beside an `Index` that holds the same configuration, and `index or Index(cfg)` is still in several modules where only tests use the fallback. Take the index alone, except in the functions that `index-carries-config-cited` takes next. The guard in [test_index_shape.py](../../tests/test_index_shape.py) fails for any other function that takes a configuration or root beside the index, or that builds an index when the caller passes none. No cited test changes in this step.
- `index-carries-config-cited`: The functions that cited tests call keep a configuration or root beside the index after `index-carries-config`, because changing their call edits those tests. `cited-test-edits` accepts the edit through an `edits:` entry on the record that cites the test ([cited tests](../github-sync.md#cited-tests)), so no test is renamed. They are `criterion_inventory` in [adoption.py](../../src/ubiq/adoption.py), `measure` in [coverage.py](../../src/ubiq/coverage.py), `close_docs` in [files.py](../../src/ubiq/files.py) with `file_link_targets` in [scan.py](../../src/ubiq/scan.py), `defined`, `source`, `diagnostics` and their helpers `_formal` and `_locate` in [proof.py](../../src/ubiq/proof.py), `select_goal` in [record_maps.py](../../src/ubiq/record_maps.py), `assemble_glossary` in [records.py](../../src/ubiq/records.py), `load_schema` and `RecordFile.read` in [schemas.py](../../src/ubiq/schemas.py), `check_support` in [support_check.py](../../src/ubiq/support_check.py), `load_symbols` in [symbols.py](../../src/ubiq/symbols.py), and `tracked_records`, `desired_from_config` and `tracked_kinds_and_records` in [sync.py](../../src/ubiq/tracking/sync.py). Take the index alone in each, delete the guard's list of held-back functions and its list of fallbacks, and update each cited test with an `edits:` entry on its record. Only `build` keeps an index of its own, as the entry point that loads the configuration.

### Sync

- `sync-thin-wrappers`: `_attention`, `_stack_of` and `_print_plan` in [sync.py](../../src/ubiq/tracking/sync.py) have one caller each and add nothing, and `_feature_path` is `proof.feature_file` of one field. `Desired.close_reason` always follows from `deferred`. `FIRST_ONLY` behaves as a `CLAIMS` entry with a constant claim. `_sync` catches `SyncError` and prints what `cmd_sync` already prints. Remove each.
- `step-pull-coverage`: Whether a pull request works on a step has one definition in [landed.py](../../src/ubiq/tracking/landed.py), and `sync.py` spells it again with a copy of `ISSUE_FIELDS`. The step marker has three spellings, and the mapping of each step to whether it is proved is built three times. Keep one function for each.
- `label-prefix-on-options`: `label_prefix` is a parameter of the five `*_desired` functions and a field of `_Context` and of `Desired`, and it always equals `cfg.sync.label_prefix`. Carry it once for the run.
- `step-spans`: `edited_steps` in [github.py](../../src/ubiq/tracking/github.py) and `step_span` in `landed.py` each parse the `steps:` block of a plan's frontmatter by hand. Keep one parser. `GitHub.pulls` and `closed_pulls` build the same fields of a pull request, so share that too.
- `tracked-stacks`: `Stack` mirrors three fields of `Desired`, and `Snapshot` carries the same records twice. Keep the tracked records on `Snapshot` and derive the stacks in `plan`. Change their symbol records in [sync.md](../../src/ubiq/tracking/sync.md) in the same pull request.
- `sync-action-table`: `main` now classifies each action in `ACTIONS`, which the audit asked for, but `NOT_DRIFT` and `REPORT_ONLY` restate two of its classes as tuples, and `_report_unbacked` and `_report_stale` each print one class that `_report` can print. Make `drift` and `_report_only` read `ACTIONS`, and print the listed classes in one function. Keep the exceptions for `unbacked` and `pending`.
- `record-prs-out-of-planner`: The `--record-prs` mode, with the status writing that `main` added, is about 200 lines inside the planner. It calls the private `_paged`, `_call` and `_issue` of `github.py`. Give `GitHub` public reads, move the mode beside `set_step_pr` in `landed.py`, and keep the [module map](../module-map.md) true.
- `generated-block-table`: Five generated blocks have five implementations: [decisions.py](../../src/ubiq/decisions.py) and [plan_index.py](../../src/ubiq/plan_index.py) share all but the kind and the rows, the test for exactly one readable block is written several times, and [reference_blocks.py](../../src/ubiq/reference_blocks.py) has its own check and rewrite. Keep one mechanism with a row for each block. Plan [fewer-commands](done/fewer-commands.md) moved these generators into `ubiq maps`, so the step can start.
- `kind-table`: `_Kind` in `sync.py` has four subclasses, and each `desired` method only unpacks the context into a public function with the same parameters. A table with a row for each kind can replace the classes. About 140 test calls use the `*_desired` functions, and `typed-work-records` changes their arguments, so do this step after it.
- `tracking-package`: Move `sync`, `github`, `landed`, and `ready` into the package [src/ubiq/tracking](../../src/ubiq/tracking) as [decision 0040](../decisions/0040-tracking-package.md) says, and make the module map and the tests that list the modules walk the package.
- `checked-package-decision`: Accept or reject [decision 0043](../decisions/0043-checked-package.md), which puts the six modules that check an author-written structure in the package `ubiq.checked`. A decision is a judgment, so the step is done with a `review` when the owner accepts it.
- `checked-package`: Move `authored`, `checked_lists`, `checked_outlines`, `checked_tables`, `checked_task_lists`, and `table_keys` into the package `src/ubiq/checked` as decision 0043 says, drop the `checked_` prefix, and add the test that pins which modules belong.

## Navigation steps

A review on 2026-12-19 asked what a person or an agent has to read before changing this repository. The structure steps above cover the code. These four cover the way in, and none of them needs a decision.

- `finish-command`: [AGENTS.md](../../AGENTS.md#before-you-finish) lists seven commands to run before a change is finished, and `local-checks-match-ci` made that list match CI. An agent still runs seven commands in every session and reads seven outputs. Add one script that runs them in order, prints only the output of a command that fails, and exits with its status, and make `AGENTS.md` name that script. A test asserts that the script runs each command that the `quality` and `test` jobs of [ci.yml](../../.github/workflows/ci.yml) run.
- `architecture-page`: No page says how the code is laid out. The [module map](../module-map.md) is a generated graph of 76 modules, and it shows imports, not jobs. Add a page of about a hundred lines that names the load path from `config` through `records` and `schemas` to `build`, says what each package holds, and says where a new check, a new generated block, and a new command go. Link it from `AGENTS.md` and the README. Generate the list of packages from their docstrings, so that the page fails `ubiq check` when a package is added.
- `done-plans-aside`: `docs/plans` holds 16 plans in one folder, six of them `done`, and this record has more than 1,200 lines. A reader who opens the folder cannot tell the six from the rest without the generated list. Decide where a `done` plan lives, for example `docs/plans/done/`, and move the six. Count first what cites them: a cited test of a `done` plan still has to resolve, and the glossary rule in [ubiq.yaml](../../ubiq.yaml) matches `docs/plans/[a-z]*.md`.
- `done-plan-move`: `done-plans-aside` moved the six `done` plans by hand, and the `record-prs` job of the [sync workflow](../../.github/workflows/github-sync.yml) sets `status: done` on `main` without moving the file, so the next finished plan would stay in `docs/plans`. Add a script that moves each `done` plan and its `.feature` file to `docs/plans/done` and rewrites the relative links to it and inside it, run it in that job before the maps are regenerated, and test that `docs/plans` holds no `done` plan.
- `readme-install-first`: The install command in [README.md](../../README.md) is at line 101, after the skill directory layout. A reader who wants to try ubiq reads how to copy five skill directories first. Put the install and a first `ubiq check` directly under "How it works", and move the skill layout below it or into [guide.md](../guide.md). Criterion AC4 of the [quick adoption goal](../goals/quick-adoption-goal.md) owns the one-sentence statement and the demo, so this step changes the order only.

## Plan issue steps

A plan must name its `issue`, and the sync never opens one, so new plans borrow the issue of another record: `fewer-commands` names #460, this plan's issue, and `decision-queue` names #118, the issue of the work tracking goal. [Decision 0026](../decisions/0026-sync-opens-plan-issues.md) proposes that the sync opens the issue of an active plan that names none. No other active plan owns the sync's record behavior, so the steps are here. They land as one stack: the proposal at the bottom, a layer for each step, and the acceptance on top. As in the [record index steps](#record-index-steps), their `requires` stay empty and the order is stated here: `plan-issue-optional`, then `plan-issue-opened`, then `plan-issue-write-back`, then `fewer-commands-own-issue`, then `decision-queue-own-issue`, and `plan-issue-decision` is done when the stack's top layer merges. Each step but the decision cites a test that fails on `main`.

- `plan-issue-decision`: Accept or reject [decision 0026](../decisions/0026-sync-opens-plan-issues.md). A decision is a judgment, so the step is done with a `review` when the owner accepts it.
- `plan-issue-optional`: `issue` becomes optional on a plan, in [plan.yaml](../../.ubiq/schemas/plan.yaml) and in `load_plan` in [sync.py](../../src/ubiq/tracking/sync.py). A plan without it passes `ubiq check`, and the sync reads it. The plan field table in [spec.md](../spec.md#plan-records) says when the sync opens the issue.
- `plan-issue-opened`: `plan_issue_desired` gives an active plan with no `issue` the marker `ubiq-plan: <plan>`, a title, and a body, and opens its issue. A step of that plan finds its parent issue by the marker; until the issue exists, the step's sub-issue link waits with a pending warning. The plan marker stays apart from the two-word step marker. [Plan behavior](../github-sync.md#plan-behavior) describes it.
- `plan-issue-write-back`: `ubiq sync github --record-prs` writes the number of the issue that carries a plan's marker into that plan as `issue`, so the `record-prs` job of the [sync workflow](../../.github/workflows/github-sync.yml) commits it as it commits a step's `pr`.
- `fewer-commands-own-issue`: Plan [fewer-commands](done/fewer-commands.md) is active and names #460, this plan's issue, so its step issues are sub-issues of #460. It drops `issue`, so the sync opens its own issue and moves the step issues under it.
- `decision-queue-own-issue`: Plan [decision-queue](decision-queue.md) is active and names #118, the issue of the work tracking goal, so its step issues are sub-issues of #118. It drops `issue`, so the sync opens its own issue and moves the step issues under it. It lands after `plan-issue-decision` in the stack, because `main` gained the plan after the stack was built.

## Schema field steps

A read of every property in [.ubiq/schemas](../../.ubiq/schemas) on commit f681087 found field names that look alike and hold different shapes, and constraints that one schema writes out again. `ubiq check` validates each record against its schema and compares no schema with another, so nothing reports them. Each fix below also adds a check that reports the same defect in a schema, so a later schema cannot bring it back. A step cites the test of that check in `checks:` in the pull request that starts it.

- `shared-primitive-refs`: [goal.yaml](../../.ubiq/schemas/goal.yaml) writes out two patterns that [primitives.yaml](../../.ubiq/schemas/primitives.yaml) defines. The `slug` pattern is inline at `adopts`, `assessed_in.goal`, and `support[].feature`. The `nonBlankText` pattern is inline at `name`, `exemption_reason`, `gap`, and the `anchor` of a location. Replace each with a `$ref` to the definition. The check reports a property whose `type` and `pattern` equal a definition in `primitives.yaml` and that does not reference it. This step changes no record and needs no decision.
- `schema-fields-decision`: Accept or reject [decision 0052](../decisions/0052-schema-field-names.md). It adds W035 (`field-name`) to `ubiq check`, which compares property names across the record schemas by three rules, and `x-ubiq-name`, a reason in the schema for a name that stands. It keeps the forms that cite a test and adds E020 for an `edits:` entry whose test the record does not cite. A decision is a judgment, so the step is done with a `review` when the owner accepts it.
- `long-plan-map`: This plan cannot hold a step that two steps wait on. Such a step makes the `plan-prerequisites` map required, and the map of this plan names every step in three lines of its description: `No prerequisites`, `Nothing waits on`, and `Implemented by pull requests`. With the four fixes below as steps, the plan has 125 steps, and with 124 the three lines were 2,333, 2,367, and 3,133 characters long, and the Markdown lint allows 1,500, so the plan passes either `ubiq maps` or the lint. Write a list of more than 20 steps in those lines as its count, so the map of a plan of this size passes both and the four steps below can require `schema-fields-decision`.
- `plural-field-pairs`: Build W035 and its plural rule: when one property name is another with `s` or `es` added, the plural holds a list of what the singular holds. W035 compares the schemas bound with `format: frontmatter`. Build `x-ubiq-name` and its E008 for a bad value. `issue` and `issues` pass. `scenarios` on a symbol, `checks`, and `steps` on a plan get a reason, because each names a different thing than its singular. A repository test asserts no W035 of this rule.
- `list-field-names`: Build the one-or-many rule: W035 reports a property that allows a value and also a list of that value. `pr` holds one pull request number or a list of them, 326 places write one number and 12 write a list, and a single form would change every plan, so `pr` gets a reason. `readme` on a skill and on an overlay gets one too, because a record names one README or a list of them.
- `one-field-shape`: Build the one-shape rule: W035 reports a property name that has two different shapes in the compared schemas. A property under `if`, `then`, `else`, or `not` narrows another and is not compared. Three names become one shape with no change to a record: a goal's `name` becomes a slug, a criterion's `requires` becomes a list of slugs, and a criterion's `support[].feature` rejects the placeholder words that a symbol's `feature` rejects. `status`, `id`, the `name` and the `reason` of a support record, and `requires` on a plan step get a reason. The repository test then asserts no W035 at all.
- `edits-cite-checks`: `ubiq check` reports E020 for an `edits:` entry whose test the same criterion, step, or feature does not cite in `checks:`, at the line of the entry. Only [cited_test_edits.py](../../scripts/cited_test_edits.py) checks that today, in CI. The rules that compare with the merge base stay in that script. The forms that cite a test do not change: `support[].check` is a location, because one of the 47 support entries points at a command, and the group and the node id are the two forms of [decision 0042](../decisions/0042-grouped-checks.md).

## Step order

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=cd8bfd378434 -->
```mermaid
flowchart LR
  accTitle: Which simplification-2 steps wait on which?
  accDescr {
    simplification-2 has 127 steps.
    No prerequisites: 116 steps.
    checked-package waits on checked-package-decision.
    constant-fields waits on constant-fields-decision.
    default-departures waits on warning-noise.
    done-plan-move waits on done-plans-aside.
    edits-cite-checks waits on schema-fields-decision.
    kind-table waits on typed-work-records.
    list-field-names waits on plural-field-pairs and schema-fields-decision.
    one-field-shape waits on list-field-names and schema-fields-decision.
    plural-field-pairs waits on long-plan-map and schema-fields-decision.
    tracking-package waits on tracking-package-decision.
    unreferenced-symbols waits on record-index.
    Nothing waits on 116 steps.
    Implemented by pull requests: 124 steps.
  }
  step_1["adoption-board (#35;583)"]
  step_2["adoption-measure-once"]
  step_3["apply-reports-errors"]
  step_4["architecture-page"]
  step_5["audit-closeout"]
  step_6["cancel-superseded-runs (#35;559)"]
  step_7["candidate-data"]
  step_8["candidate-state"]
  step_9["check-hot-paths (#35;539)"]
  step_10["check-skips-proof-comments"]
  step_11["checked-package"]
  step_12["checked-package-decision"]
  step_13["ci-health-flag (#35;591)"]
  step_14["cli-error-contract (#35;552)"]
  step_15["cli-parser-guard (#35;587)"]
  step_16["cli-shared-setup (#35;551)"]
  step_17["commit-author-check (#35;566)"]
  step_18["compare-reads-used"]
  step_19["concurrent-reads"]
  step_20["config-validation-helpers"]
  step_21["configured-record-paths"]
  step_22["confirm-comments"]
  step_23["constant-fields"]
  step_24["constant-fields-decision"]
  step_25["dead-code-sweep (#35;553)"]
  step_26["decision-queue-own-issue"]
  step_27["decisions-log-state (#35;577)"]
  step_28["default-departures"]
  step_29["delimiter-parsed-once"]
  step_30["done-plan-move"]
  step_31["done-plans-aside"]
  step_32["edited-skips-sync"]
  step_33["edits-cite-checks"]
  step_34["fact-homes-refresh (#35;570)"]
  step_35["fewer-commands-own-issue"]
  step_36["finish-command"]
  step_37["first-run-finding (#35;585)"]
  step_38["frontmatter-key-lines (#35;546)"]
  step_39["gap-fields"]
  step_40["generated-block-table"]
  step_41["generated-reference-blocks (#35;589)"]
  step_42["github-etags"]
  step_43["github-paging (#35;537)"]
  step_44["goals-readme-trim (#35;569)"]
  step_45["governance-example (#35;580)"]
  step_46["guide-stale-sections (#35;568)"]
  step_47["hoist-lazy-imports (#35;541)"]
  step_48["index-carries-config (#35;897)"]
  step_49["index-carries-config-cited (#35;907)"]
  step_50["index-documents (#35;497)"]
  step_51["index-frontmatter (#35;495)"]
  step_52["index-only-reads (#35;543)"]
  step_53["index-query (#35;500)"]
  step_54["index-schemas (#35;499)"]
  step_55["index-vocabulary (#35;496)"]
  step_56["index-walk (#35;498)"]
  step_57["kind-table"]
  step_58["label-prefix-on-options"]
  step_59["leaf-types-module (#35;542)"]
  step_60["lenient-vocabulary"]
  step_61["lint-type-scope (#35;565)"]
  step_62["list-field-names"]
  step_63["load-config-sections (#35;544)"]
  step_64["local-checks-match-ci (#35;564)"]
  step_65["long-check-functions"]
  step_66["long-plan-map"]
  step_67["macos-test-timeout"]
  step_68["malformed-input-guard (#35;586)"]
  step_69["malformed-record-crash (#35;534)"]
  step_70["merged-from-closed-list"]
  step_71["module-jobs (#35;547)"]
  step_72["one-fence-reader (#35;545)"]
  step_73["one-field-shape"]
  step_74["one-home-for-repeated-facts (#35;571)"]
  step_75["pinned-docs-match-release (#35;584)"]
  step_76["plan-issue-decision"]
  step_77["plan-issue-opened"]
  step_78["plan-issue-optional"]
  step_79["plan-issue-write-back"]
  step_80["plural-field-pairs"]
  step_81["proof-judgment (#35;548)"]
  step_82["query-filters"]
  step_83["reachable-indexes (#35;574)"]
  step_84["readme-install-first"]
  step_85["record-hygiene"]
  step_86["record-index (#35;437)"]
  step_87["record-index-proof (#35;575)"]
  step_88["record-prs-out-of-planner"]
  step_89["release-dry-run (#35;593)"]
  step_90["release-recipe-tag (#35;592)"]
  step_91["release-wait-shared"]
  step_92["repo-tests-marker (#35;556)"]
  step_93["required-checks-review (#35;562)"]
  step_94["results-and-apply-errors (#35;536)"]
  step_95["scan-errors-always-kept"]
  step_96["schema-check-once (#35;494)"]
  step_97["schema-fields-decision"]
  step_98["self-check-fixture (#35;540)"]
  step_99["shared-primitive-refs"]
  step_100["snapshot-skips-closed-links"]
  step_101["spec-stale-statements (#35;567)"]
  step_102["split-sync-module (#35;550)"]
  step_103["stability-page (#35;573)"]
  step_104["status-follows-proof (#35;576)"]
  step_105["status-proof-warnings (#35;590)"]
  step_106["step-pull-coverage"]
  step_107["step-spans"]
  step_108["structure-lint-ratchet (#35;588)"]
  step_109["symbols-once (#35;538)"]
  step_110["sync-action-table"]
  step_111["sync-apply-queue (#35;561)"]
  step_112["sync-check-named-pr"]
  step_113["sync-check-quota (#35;560)"]
  step_114["sync-check-shared-reads"]
  step_115["sync-plan-shape (#35;549)"]
  step_116["sync-root-flag (#35;535)"]
  step_117["sync-thin-wrappers"]
  step_118["test-git-isolation (#35;554)"]
  step_119["toolchain-deadlines (#35;563)"]
  step_120["tracked-stacks"]
  step_121["tracking-package"]
  step_122["tracking-package-decision"]
  step_123["typed-work-records"]
  step_124["unreachable-branches"]
  step_125["unreferenced-symbols (#35;440)"]
  step_126["warning-noise (#35;581)"]
  step_127["workflow-code-to-scripts (#35;557)"]
  pr_599["Pull request #35;599"]
  pr_886["Pull request #35;886"]
  pr_721["Pull request #35;721"]
  pr_961["Pull request #35;961"]
  pr_618["Pull request #35;618"]
  pr_882["Pull request #35;882"]
  pr_632["Pull request #35;632"]
  pr_749["Pull request #35;749"]
  pr_952["Pull request #35;952"]
  pr_953["Pull request #35;953"]
  pr_624["Pull request #35;624"]
  pr_610["Pull request #35;610"]
  pr_608["Pull request #35;608"]
  pr_609["Pull request #35;609"]
  pr_623["Pull request #35;623"]
  pr_752["Pull request #35;752"]
  pr_753["Pull request #35;753"]
  pr_884["Pull request #35;884"]
  pr_459["Pull request #35;459"]
  pr_1011["Pull request #35;1011"]
  pr_1012["Pull request #35;1012"]
  pr_653["Pull request #35;653"]
  pr_754["Pull request #35;754"]
  pr_597["Pull request #35;597"]
  pr_934["Pull request #35;934"]
  pr_965["Pull request #35;965"]
  pr_959["Pull request #35;959"]
  pr_706["Pull request #35;706"]
  pr_1023["Pull request #35;1023"]
  pr_603["Pull request #35;603"]
  pr_678["Pull request #35;678"]
  pr_962["Pull request #35;962"]
  pr_612["Pull request #35;612"]
  pr_638["Pull request #35;638"]
  pr_607["Pull request #35;607"]
  pr_722["Pull request #35;722"]
  pr_630["Pull request #35;630"]
  pr_602["Pull request #35;602"]
  pr_598["Pull request #35;598"]
  pr_601["Pull request #35;601"]
  pr_633["Pull request #35;633"]
  pr_889["Pull request #35;889"]
  pr_895["Pull request #35;895"]
  pr_512["Pull request #35;512"]
  pr_507["Pull request #35;507"]
  pr_635["Pull request #35;635"]
  pr_511["Pull request #35;511"]
  pr_510["Pull request #35;510"]
  pr_508["Pull request #35;508"]
  pr_515["Pull request #35;515"]
  pr_885["Pull request #35;885"]
  pr_634["Pull request #35;634"]
  pr_883["Pull request #35;883"]
  pr_654["Pull request #35;654"]
  pr_1025["Pull request #35;1025"]
  pr_636["Pull request #35;636"]
  pr_622["Pull request #35;622"]
  pr_1029["Pull request #35;1029"]
  pr_628["Pull request #35;628"]
  pr_627["Pull request #35;627"]
  pr_723["Pull request #35;723"]
  pr_639["Pull request #35;639"]
  pr_637["Pull request #35;637"]
  pr_1024["Pull request #35;1024"]
  pr_604["Pull request #35;604"]
  pr_625["Pull request #35;625"]
  pr_682["Pull request #35;682"]
  pr_677["Pull request #35;677"]
  pr_680["Pull request #35;680"]
  pr_681["Pull request #35;681"]
  pr_679["Pull request #35;679"]
  pr_1026["Pull request #35;1026"]
  pr_640["Pull request #35;640"]
  pr_605["Pull request #35;605"]
  pr_960["Pull request #35;960"]
  pr_461["Pull request #35;461"]
  pr_509["Pull request #35;509"]
  pr_703["Pull request #35;703"]
  pr_617["Pull request #35;617"]
  pr_644["Pull request #35;644"]
  pr_615["Pull request #35;615"]
  pr_714["Pull request #35;714"]
  pr_629["Pull request #35;629"]
  pr_501["Pull request #35;501"]
  pr_1027["Pull request #35;1027"]
  pr_614["Pull request #35;614"]
  pr_1028["Pull request #35;1028"]
  pr_750["Pull request #35;750"]
  pr_600["Pull request #35;600"]
  pr_642["Pull request #35;642"]
  pr_611["Pull request #35;611"]
  pr_595["Pull request #35;595"]
  pr_596["Pull request #35;596"]
  pr_643["Pull request #35;643"]
  pr_631["Pull request #35;631"]
  pr_620["Pull request #35;620"]
  pr_708["Pull request #35;708"]
  pr_619["Pull request #35;619"]
  pr_707["Pull request #35;707"]
  pr_641["Pull request #35;641"]
  pr_606["Pull request #35;606"]
  pr_613["Pull request #35;613"]
  pr_621["Pull request #35;621"]
  pr_915["Pull request #35;915"]
  pr_903["Pull request #35;903"]
  pr_520["Pull request #35;520"]
  pr_594["Pull request #35;594"]
  pr_616["Pull request #35;616"]
  step_12 --> step_11
  step_24 --> step_23
  step_126 --> step_28
  step_31 --> step_30
  step_97 --> step_33
  step_123 --> step_57
  step_80 --> step_62
  step_97 --> step_62
  step_62 --> step_73
  step_97 --> step_73
  step_66 --> step_80
  step_97 --> step_80
  step_122 --> step_121
  step_86 --> step_125
  step_1 -->|implemented by| pr_599
  step_2 -->|implemented by| pr_886
  step_3 -->|implemented by| pr_721
  step_4 -->|implemented by| pr_961
  step_6 -->|implemented by| pr_618
  step_7 -->|implemented by| pr_882
  step_8 -->|implemented by| pr_882
  step_9 -->|implemented by| pr_632
  step_10 -->|implemented by| pr_749
  step_11 -->|implemented by| pr_952
  step_12 -->|implemented by| pr_953
  step_13 -->|implemented by| pr_624
  step_14 -->|implemented by| pr_610
  step_15 -->|implemented by| pr_608
  step_16 -->|implemented by| pr_609
  step_17 -->|implemented by| pr_623
  step_18 -->|implemented by| pr_752
  step_19 -->|implemented by| pr_753
  step_20 -->|implemented by| pr_884
  step_22 -->|implemented by| pr_459
  step_23 -->|implemented by| pr_1011
  step_24 -->|implemented by| pr_1012
  step_25 -->|implemented by| pr_653
  step_26 -->|implemented by| pr_754
  step_27 -->|implemented by| pr_597
  step_28 -->|implemented by| pr_934
  step_29 -->|implemented by| pr_884
  step_30 -->|implemented by| pr_965
  step_31 -->|implemented by| pr_959
  step_32 -->|implemented by| pr_706
  step_33 -->|implemented by| pr_1023
  step_34 -->|implemented by| pr_603
  step_35 -->|implemented by| pr_678
  step_36 -->|implemented by| pr_962
  step_37 -->|implemented by| pr_612
  step_38 -->|implemented by| pr_638
  step_41 -->|implemented by| pr_607
  step_42 -->|implemented by| pr_722
  step_43 -->|implemented by| pr_630
  step_44 -->|implemented by| pr_602
  step_45 -->|implemented by| pr_598
  step_46 -->|implemented by| pr_601
  step_47 -->|implemented by| pr_633
  step_48 -->|implemented by| pr_889
  step_49 -->|implemented by| pr_895
  step_50 -->|implemented by| pr_512
  step_51 -->|implemented by| pr_507
  step_52 -->|implemented by| pr_635
  step_53 -->|implemented by| pr_511
  step_54 -->|implemented by| pr_510
  step_55 -->|implemented by| pr_508
  step_56 -->|implemented by| pr_515
  step_58 -->|implemented by| pr_885
  step_59 -->|implemented by| pr_634
  step_60 -->|implemented by| pr_883
  step_61 -->|implemented by| pr_654
  step_62 -->|implemented by| pr_1025
  step_63 -->|implemented by| pr_636
  step_64 -->|implemented by| pr_622
  step_66 -->|implemented by| pr_1029
  step_68 -->|implemented by| pr_628
  step_69 -->|implemented by| pr_627
  step_70 -->|implemented by| pr_723
  step_71 -->|implemented by| pr_639
  step_72 -->|implemented by| pr_637
  step_73 -->|implemented by| pr_1024
  step_74 -->|implemented by| pr_604
  step_75 -->|implemented by| pr_625
  step_76 -->|implemented by| pr_682
  step_76 -->|implemented by| pr_677
  step_77 -->|implemented by| pr_680
  step_78 -->|implemented by| pr_681
  step_79 -->|implemented by| pr_679
  step_80 -->|implemented by| pr_1026
  step_81 -->|implemented by| pr_640
  step_82 -->|implemented by| pr_882
  step_83 -->|implemented by| pr_605
  step_84 -->|implemented by| pr_960
  step_86 -->|implemented by| pr_461
  step_86 -->|implemented by| pr_508
  step_86 -->|implemented by| pr_509
  step_86 -->|implemented by| pr_511
  step_86 -->|implemented by| pr_512
  step_86 -->|implemented by| pr_703
  step_87 -->|implemented by| pr_703
  step_88 -->|implemented by| pr_885
  step_89 -->|implemented by| pr_617
  step_90 -->|implemented by| pr_644
  step_91 -->|implemented by| pr_886
  step_92 -->|implemented by| pr_615
  step_93 -->|implemented by| pr_714
  step_94 -->|implemented by| pr_629
  step_95 -->|implemented by| pr_883
  step_96 -->|implemented by| pr_501
  step_97 -->|implemented by| pr_1027
  step_98 -->|implemented by| pr_614
  step_99 -->|implemented by| pr_1028
  step_100 -->|implemented by| pr_750
  step_101 -->|implemented by| pr_600
  step_102 -->|implemented by| pr_642
  step_103 -->|implemented by| pr_611
  step_104 -->|implemented by| pr_595
  step_105 -->|implemented by| pr_596
  step_106 -->|implemented by| pr_885
  step_107 -->|implemented by| pr_885
  step_108 -->|implemented by| pr_643
  step_109 -->|implemented by| pr_631
  step_110 -->|implemented by| pr_885
  step_111 -->|implemented by| pr_620
  step_112 -->|implemented by| pr_708
  step_113 -->|implemented by| pr_619
  step_114 -->|implemented by| pr_707
  step_115 -->|implemented by| pr_641
  step_116 -->|implemented by| pr_606
  step_117 -->|implemented by| pr_885
  step_118 -->|implemented by| pr_613
  step_119 -->|implemented by| pr_621
  step_120 -->|implemented by| pr_885
  step_121 -->|implemented by| pr_915
  step_122 -->|implemented by| pr_903
  step_124 -->|implemented by| pr_884
  step_125 -->|implemented by| pr_520
  step_126 -->|implemented by| pr_594
  step_127 -->|implemented by| pr_616
  click step_1 "https://github.com/Ltilak13/ubiq/issues/583"
  click step_6 "https://github.com/Ltilak13/ubiq/issues/559"
  click step_9 "https://github.com/Ltilak13/ubiq/issues/539"
  click step_13 "https://github.com/Ltilak13/ubiq/issues/591"
  click step_14 "https://github.com/Ltilak13/ubiq/issues/552"
  click step_15 "https://github.com/Ltilak13/ubiq/issues/587"
  click step_16 "https://github.com/Ltilak13/ubiq/issues/551"
  click step_17 "https://github.com/Ltilak13/ubiq/issues/566"
  click step_25 "https://github.com/Ltilak13/ubiq/issues/553"
  click step_27 "https://github.com/Ltilak13/ubiq/issues/577"
  click step_34 "https://github.com/Ltilak13/ubiq/issues/570"
  click step_37 "https://github.com/Ltilak13/ubiq/issues/585"
  click step_38 "https://github.com/Ltilak13/ubiq/issues/546"
  click step_41 "https://github.com/Ltilak13/ubiq/issues/589"
  click step_43 "https://github.com/Ltilak13/ubiq/issues/537"
  click step_44 "https://github.com/Ltilak13/ubiq/issues/569"
  click step_45 "https://github.com/Ltilak13/ubiq/issues/580"
  click step_46 "https://github.com/Ltilak13/ubiq/issues/568"
  click step_47 "https://github.com/Ltilak13/ubiq/issues/541"
  click step_48 "https://github.com/Ltilak13/ubiq/issues/897"
  click step_49 "https://github.com/Ltilak13/ubiq/issues/907"
  click step_50 "https://github.com/Ltilak13/ubiq/issues/497"
  click step_51 "https://github.com/Ltilak13/ubiq/issues/495"
  click step_52 "https://github.com/Ltilak13/ubiq/issues/543"
  click step_53 "https://github.com/Ltilak13/ubiq/issues/500"
  click step_54 "https://github.com/Ltilak13/ubiq/issues/499"
  click step_55 "https://github.com/Ltilak13/ubiq/issues/496"
  click step_56 "https://github.com/Ltilak13/ubiq/issues/498"
  click step_59 "https://github.com/Ltilak13/ubiq/issues/542"
  click step_61 "https://github.com/Ltilak13/ubiq/issues/565"
  click step_63 "https://github.com/Ltilak13/ubiq/issues/544"
  click step_64 "https://github.com/Ltilak13/ubiq/issues/564"
  click step_68 "https://github.com/Ltilak13/ubiq/issues/586"
  click step_69 "https://github.com/Ltilak13/ubiq/issues/534"
  click step_71 "https://github.com/Ltilak13/ubiq/issues/547"
  click step_72 "https://github.com/Ltilak13/ubiq/issues/545"
  click step_74 "https://github.com/Ltilak13/ubiq/issues/571"
  click step_75 "https://github.com/Ltilak13/ubiq/issues/584"
  click step_81 "https://github.com/Ltilak13/ubiq/issues/548"
  click step_83 "https://github.com/Ltilak13/ubiq/issues/574"
  click step_86 "https://github.com/Ltilak13/ubiq/issues/437"
  click step_87 "https://github.com/Ltilak13/ubiq/issues/575"
  click step_89 "https://github.com/Ltilak13/ubiq/issues/593"
  click step_90 "https://github.com/Ltilak13/ubiq/issues/592"
  click step_92 "https://github.com/Ltilak13/ubiq/issues/556"
  click step_93 "https://github.com/Ltilak13/ubiq/issues/562"
  click step_94 "https://github.com/Ltilak13/ubiq/issues/536"
  click step_96 "https://github.com/Ltilak13/ubiq/issues/494"
  click step_98 "https://github.com/Ltilak13/ubiq/issues/540"
  click step_101 "https://github.com/Ltilak13/ubiq/issues/567"
  click step_102 "https://github.com/Ltilak13/ubiq/issues/550"
  click step_103 "https://github.com/Ltilak13/ubiq/issues/573"
  click step_104 "https://github.com/Ltilak13/ubiq/issues/576"
  click step_105 "https://github.com/Ltilak13/ubiq/issues/590"
  click step_108 "https://github.com/Ltilak13/ubiq/issues/588"
  click step_109 "https://github.com/Ltilak13/ubiq/issues/538"
  click step_111 "https://github.com/Ltilak13/ubiq/issues/561"
  click step_113 "https://github.com/Ltilak13/ubiq/issues/560"
  click step_115 "https://github.com/Ltilak13/ubiq/issues/549"
  click step_116 "https://github.com/Ltilak13/ubiq/issues/535"
  click step_118 "https://github.com/Ltilak13/ubiq/issues/554"
  click step_119 "https://github.com/Ltilak13/ubiq/issues/563"
  click step_125 "https://github.com/Ltilak13/ubiq/issues/440"
  click step_126 "https://github.com/Ltilak13/ubiq/issues/581"
  click step_127 "https://github.com/Ltilak13/ubiq/issues/557"
  click pr_599 "https://github.com/Ltilak13/ubiq/pull/599"
  click pr_886 "https://github.com/Ltilak13/ubiq/pull/886"
  click pr_721 "https://github.com/Ltilak13/ubiq/pull/721"
  click pr_961 "https://github.com/Ltilak13/ubiq/pull/961"
  click pr_618 "https://github.com/Ltilak13/ubiq/pull/618"
  click pr_882 "https://github.com/Ltilak13/ubiq/pull/882"
  click pr_632 "https://github.com/Ltilak13/ubiq/pull/632"
  click pr_749 "https://github.com/Ltilak13/ubiq/pull/749"
  click pr_952 "https://github.com/Ltilak13/ubiq/pull/952"
  click pr_953 "https://github.com/Ltilak13/ubiq/pull/953"
  click pr_624 "https://github.com/Ltilak13/ubiq/pull/624"
  click pr_610 "https://github.com/Ltilak13/ubiq/pull/610"
  click pr_608 "https://github.com/Ltilak13/ubiq/pull/608"
  click pr_609 "https://github.com/Ltilak13/ubiq/pull/609"
  click pr_623 "https://github.com/Ltilak13/ubiq/pull/623"
  click pr_752 "https://github.com/Ltilak13/ubiq/pull/752"
  click pr_753 "https://github.com/Ltilak13/ubiq/pull/753"
  click pr_884 "https://github.com/Ltilak13/ubiq/pull/884"
  click pr_459 "https://github.com/Ltilak13/ubiq/pull/459"
  click pr_1011 "https://github.com/Ltilak13/ubiq/pull/1011"
  click pr_1012 "https://github.com/Ltilak13/ubiq/pull/1012"
  click pr_653 "https://github.com/Ltilak13/ubiq/pull/653"
  click pr_754 "https://github.com/Ltilak13/ubiq/pull/754"
  click pr_597 "https://github.com/Ltilak13/ubiq/pull/597"
  click pr_934 "https://github.com/Ltilak13/ubiq/pull/934"
  click pr_965 "https://github.com/Ltilak13/ubiq/pull/965"
  click pr_959 "https://github.com/Ltilak13/ubiq/pull/959"
  click pr_706 "https://github.com/Ltilak13/ubiq/pull/706"
  click pr_1023 "https://github.com/Ltilak13/ubiq/pull/1023"
  click pr_603 "https://github.com/Ltilak13/ubiq/pull/603"
  click pr_678 "https://github.com/Ltilak13/ubiq/pull/678"
  click pr_962 "https://github.com/Ltilak13/ubiq/pull/962"
  click pr_612 "https://github.com/Ltilak13/ubiq/pull/612"
  click pr_638 "https://github.com/Ltilak13/ubiq/pull/638"
  click pr_607 "https://github.com/Ltilak13/ubiq/pull/607"
  click pr_722 "https://github.com/Ltilak13/ubiq/pull/722"
  click pr_630 "https://github.com/Ltilak13/ubiq/pull/630"
  click pr_602 "https://github.com/Ltilak13/ubiq/pull/602"
  click pr_598 "https://github.com/Ltilak13/ubiq/pull/598"
  click pr_601 "https://github.com/Ltilak13/ubiq/pull/601"
  click pr_633 "https://github.com/Ltilak13/ubiq/pull/633"
  click pr_889 "https://github.com/Ltilak13/ubiq/pull/889"
  click pr_895 "https://github.com/Ltilak13/ubiq/pull/895"
  click pr_512 "https://github.com/Ltilak13/ubiq/pull/512"
  click pr_507 "https://github.com/Ltilak13/ubiq/pull/507"
  click pr_635 "https://github.com/Ltilak13/ubiq/pull/635"
  click pr_511 "https://github.com/Ltilak13/ubiq/pull/511"
  click pr_510 "https://github.com/Ltilak13/ubiq/pull/510"
  click pr_508 "https://github.com/Ltilak13/ubiq/pull/508"
  click pr_515 "https://github.com/Ltilak13/ubiq/pull/515"
  click pr_885 "https://github.com/Ltilak13/ubiq/pull/885"
  click pr_634 "https://github.com/Ltilak13/ubiq/pull/634"
  click pr_883 "https://github.com/Ltilak13/ubiq/pull/883"
  click pr_654 "https://github.com/Ltilak13/ubiq/pull/654"
  click pr_1025 "https://github.com/Ltilak13/ubiq/pull/1025"
  click pr_636 "https://github.com/Ltilak13/ubiq/pull/636"
  click pr_622 "https://github.com/Ltilak13/ubiq/pull/622"
  click pr_1029 "https://github.com/Ltilak13/ubiq/pull/1029"
  click pr_628 "https://github.com/Ltilak13/ubiq/pull/628"
  click pr_627 "https://github.com/Ltilak13/ubiq/pull/627"
  click pr_723 "https://github.com/Ltilak13/ubiq/pull/723"
  click pr_639 "https://github.com/Ltilak13/ubiq/pull/639"
  click pr_637 "https://github.com/Ltilak13/ubiq/pull/637"
  click pr_1024 "https://github.com/Ltilak13/ubiq/pull/1024"
  click pr_604 "https://github.com/Ltilak13/ubiq/pull/604"
  click pr_625 "https://github.com/Ltilak13/ubiq/pull/625"
  click pr_682 "https://github.com/Ltilak13/ubiq/pull/682"
  click pr_677 "https://github.com/Ltilak13/ubiq/pull/677"
  click pr_680 "https://github.com/Ltilak13/ubiq/pull/680"
  click pr_681 "https://github.com/Ltilak13/ubiq/pull/681"
  click pr_679 "https://github.com/Ltilak13/ubiq/pull/679"
  click pr_1026 "https://github.com/Ltilak13/ubiq/pull/1026"
  click pr_640 "https://github.com/Ltilak13/ubiq/pull/640"
  click pr_605 "https://github.com/Ltilak13/ubiq/pull/605"
  click pr_960 "https://github.com/Ltilak13/ubiq/pull/960"
  click pr_461 "https://github.com/Ltilak13/ubiq/pull/461"
  click pr_509 "https://github.com/Ltilak13/ubiq/pull/509"
  click pr_703 "https://github.com/Ltilak13/ubiq/pull/703"
  click pr_617 "https://github.com/Ltilak13/ubiq/pull/617"
  click pr_644 "https://github.com/Ltilak13/ubiq/pull/644"
  click pr_615 "https://github.com/Ltilak13/ubiq/pull/615"
  click pr_714 "https://github.com/Ltilak13/ubiq/pull/714"
  click pr_629 "https://github.com/Ltilak13/ubiq/pull/629"
  click pr_501 "https://github.com/Ltilak13/ubiq/pull/501"
  click pr_1027 "https://github.com/Ltilak13/ubiq/pull/1027"
  click pr_614 "https://github.com/Ltilak13/ubiq/pull/614"
  click pr_1028 "https://github.com/Ltilak13/ubiq/pull/1028"
  click pr_750 "https://github.com/Ltilak13/ubiq/pull/750"
  click pr_600 "https://github.com/Ltilak13/ubiq/pull/600"
  click pr_642 "https://github.com/Ltilak13/ubiq/pull/642"
  click pr_611 "https://github.com/Ltilak13/ubiq/pull/611"
  click pr_595 "https://github.com/Ltilak13/ubiq/pull/595"
  click pr_596 "https://github.com/Ltilak13/ubiq/pull/596"
  click pr_643 "https://github.com/Ltilak13/ubiq/pull/643"
  click pr_631 "https://github.com/Ltilak13/ubiq/pull/631"
  click pr_620 "https://github.com/Ltilak13/ubiq/pull/620"
  click pr_708 "https://github.com/Ltilak13/ubiq/pull/708"
  click pr_619 "https://github.com/Ltilak13/ubiq/pull/619"
  click pr_707 "https://github.com/Ltilak13/ubiq/pull/707"
  click pr_641 "https://github.com/Ltilak13/ubiq/pull/641"
  click pr_606 "https://github.com/Ltilak13/ubiq/pull/606"
  click pr_613 "https://github.com/Ltilak13/ubiq/pull/613"
  click pr_621 "https://github.com/Ltilak13/ubiq/pull/621"
  click pr_915 "https://github.com/Ltilak13/ubiq/pull/915"
  click pr_903 "https://github.com/Ltilak13/ubiq/pull/903"
  click pr_520 "https://github.com/Ltilak13/ubiq/pull/520"
  click pr_594 "https://github.com/Ltilak13/ubiq/pull/594"
  click pr_616 "https://github.com/Ltilak13/ubiq/pull/616"
```

**Open the records**

- [adoption-board (#583)](https://github.com/Ltilak13/ubiq/issues/583)
- [cancel-superseded-runs (#559)](https://github.com/Ltilak13/ubiq/issues/559)
- [check-hot-paths (#539)](https://github.com/Ltilak13/ubiq/issues/539)
- [ci-health-flag (#591)](https://github.com/Ltilak13/ubiq/issues/591)
- [cli-error-contract (#552)](https://github.com/Ltilak13/ubiq/issues/552)
- [cli-parser-guard (#587)](https://github.com/Ltilak13/ubiq/issues/587)
- [cli-shared-setup (#551)](https://github.com/Ltilak13/ubiq/issues/551)
- [commit-author-check (#566)](https://github.com/Ltilak13/ubiq/issues/566)
- [dead-code-sweep (#553)](https://github.com/Ltilak13/ubiq/issues/553)
- [decisions-log-state (#577)](https://github.com/Ltilak13/ubiq/issues/577)
- [fact-homes-refresh (#570)](https://github.com/Ltilak13/ubiq/issues/570)
- [first-run-finding (#585)](https://github.com/Ltilak13/ubiq/issues/585)
- [frontmatter-key-lines (#546)](https://github.com/Ltilak13/ubiq/issues/546)
- [generated-reference-blocks (#589)](https://github.com/Ltilak13/ubiq/issues/589)
- [github-paging (#537)](https://github.com/Ltilak13/ubiq/issues/537)
- [goals-readme-trim (#569)](https://github.com/Ltilak13/ubiq/issues/569)
- [governance-example (#580)](https://github.com/Ltilak13/ubiq/issues/580)
- [guide-stale-sections (#568)](https://github.com/Ltilak13/ubiq/issues/568)
- [hoist-lazy-imports (#541)](https://github.com/Ltilak13/ubiq/issues/541)
- [index-carries-config (#897)](https://github.com/Ltilak13/ubiq/issues/897)
- [index-carries-config-cited (#907)](https://github.com/Ltilak13/ubiq/issues/907)
- [index-documents (#497)](https://github.com/Ltilak13/ubiq/issues/497)
- [index-frontmatter (#495)](https://github.com/Ltilak13/ubiq/issues/495)
- [index-only-reads (#543)](https://github.com/Ltilak13/ubiq/issues/543)
- [index-query (#500)](https://github.com/Ltilak13/ubiq/issues/500)
- [index-schemas (#499)](https://github.com/Ltilak13/ubiq/issues/499)
- [index-vocabulary (#496)](https://github.com/Ltilak13/ubiq/issues/496)
- [index-walk (#498)](https://github.com/Ltilak13/ubiq/issues/498)
- [leaf-types-module (#542)](https://github.com/Ltilak13/ubiq/issues/542)
- [lint-type-scope (#565)](https://github.com/Ltilak13/ubiq/issues/565)
- [load-config-sections (#544)](https://github.com/Ltilak13/ubiq/issues/544)
- [local-checks-match-ci (#564)](https://github.com/Ltilak13/ubiq/issues/564)
- [malformed-input-guard (#586)](https://github.com/Ltilak13/ubiq/issues/586)
- [malformed-record-crash (#534)](https://github.com/Ltilak13/ubiq/issues/534)
- [module-jobs (#547)](https://github.com/Ltilak13/ubiq/issues/547)
- [one-fence-reader (#545)](https://github.com/Ltilak13/ubiq/issues/545)
- [one-home-for-repeated-facts (#571)](https://github.com/Ltilak13/ubiq/issues/571)
- [pinned-docs-match-release (#584)](https://github.com/Ltilak13/ubiq/issues/584)
- [proof-judgment (#548)](https://github.com/Ltilak13/ubiq/issues/548)
- [reachable-indexes (#574)](https://github.com/Ltilak13/ubiq/issues/574)
- [record-index (#437)](https://github.com/Ltilak13/ubiq/issues/437)
- [record-index-proof (#575)](https://github.com/Ltilak13/ubiq/issues/575)
- [release-dry-run (#593)](https://github.com/Ltilak13/ubiq/issues/593)
- [release-recipe-tag (#592)](https://github.com/Ltilak13/ubiq/issues/592)
- [repo-tests-marker (#556)](https://github.com/Ltilak13/ubiq/issues/556)
- [required-checks-review (#562)](https://github.com/Ltilak13/ubiq/issues/562)
- [results-and-apply-errors (#536)](https://github.com/Ltilak13/ubiq/issues/536)
- [schema-check-once (#494)](https://github.com/Ltilak13/ubiq/issues/494)
- [self-check-fixture (#540)](https://github.com/Ltilak13/ubiq/issues/540)
- [spec-stale-statements (#567)](https://github.com/Ltilak13/ubiq/issues/567)
- [split-sync-module (#550)](https://github.com/Ltilak13/ubiq/issues/550)
- [stability-page (#573)](https://github.com/Ltilak13/ubiq/issues/573)
- [status-follows-proof (#576)](https://github.com/Ltilak13/ubiq/issues/576)
- [status-proof-warnings (#590)](https://github.com/Ltilak13/ubiq/issues/590)
- [structure-lint-ratchet (#588)](https://github.com/Ltilak13/ubiq/issues/588)
- [symbols-once (#538)](https://github.com/Ltilak13/ubiq/issues/538)
- [sync-apply-queue (#561)](https://github.com/Ltilak13/ubiq/issues/561)
- [sync-check-quota (#560)](https://github.com/Ltilak13/ubiq/issues/560)
- [sync-plan-shape (#549)](https://github.com/Ltilak13/ubiq/issues/549)
- [sync-root-flag (#535)](https://github.com/Ltilak13/ubiq/issues/535)
- [test-git-isolation (#554)](https://github.com/Ltilak13/ubiq/issues/554)
- [toolchain-deadlines (#563)](https://github.com/Ltilak13/ubiq/issues/563)
- [unreferenced-symbols (#440)](https://github.com/Ltilak13/ubiq/issues/440)
- [warning-noise (#581)](https://github.com/Ltilak13/ubiq/issues/581)
- [workflow-code-to-scripts (#557)](https://github.com/Ltilak13/ubiq/issues/557)
- [Pull request #599](https://github.com/Ltilak13/ubiq/pull/599)
- [Pull request #886](https://github.com/Ltilak13/ubiq/pull/886)
- [Pull request #721](https://github.com/Ltilak13/ubiq/pull/721)
- [Pull request #961](https://github.com/Ltilak13/ubiq/pull/961)
- [Pull request #618](https://github.com/Ltilak13/ubiq/pull/618)
- [Pull request #882](https://github.com/Ltilak13/ubiq/pull/882)
- [Pull request #632](https://github.com/Ltilak13/ubiq/pull/632)
- [Pull request #749](https://github.com/Ltilak13/ubiq/pull/749)
- [Pull request #952](https://github.com/Ltilak13/ubiq/pull/952)
- [Pull request #953](https://github.com/Ltilak13/ubiq/pull/953)
- [Pull request #624](https://github.com/Ltilak13/ubiq/pull/624)
- [Pull request #610](https://github.com/Ltilak13/ubiq/pull/610)
- [Pull request #608](https://github.com/Ltilak13/ubiq/pull/608)
- [Pull request #609](https://github.com/Ltilak13/ubiq/pull/609)
- [Pull request #623](https://github.com/Ltilak13/ubiq/pull/623)
- [Pull request #752](https://github.com/Ltilak13/ubiq/pull/752)
- [Pull request #753](https://github.com/Ltilak13/ubiq/pull/753)
- [Pull request #884](https://github.com/Ltilak13/ubiq/pull/884)
- [Pull request #459](https://github.com/Ltilak13/ubiq/pull/459)
- [Pull request #1011](https://github.com/Ltilak13/ubiq/pull/1011)
- [Pull request #1012](https://github.com/Ltilak13/ubiq/pull/1012)
- [Pull request #653](https://github.com/Ltilak13/ubiq/pull/653)
- [Pull request #754](https://github.com/Ltilak13/ubiq/pull/754)
- [Pull request #597](https://github.com/Ltilak13/ubiq/pull/597)
- [Pull request #934](https://github.com/Ltilak13/ubiq/pull/934)
- [Pull request #965](https://github.com/Ltilak13/ubiq/pull/965)
- [Pull request #959](https://github.com/Ltilak13/ubiq/pull/959)
- [Pull request #706](https://github.com/Ltilak13/ubiq/pull/706)
- [Pull request #1023](https://github.com/Ltilak13/ubiq/pull/1023)
- [Pull request #603](https://github.com/Ltilak13/ubiq/pull/603)
- [Pull request #678](https://github.com/Ltilak13/ubiq/pull/678)
- [Pull request #962](https://github.com/Ltilak13/ubiq/pull/962)
- [Pull request #612](https://github.com/Ltilak13/ubiq/pull/612)
- [Pull request #638](https://github.com/Ltilak13/ubiq/pull/638)
- [Pull request #607](https://github.com/Ltilak13/ubiq/pull/607)
- [Pull request #722](https://github.com/Ltilak13/ubiq/pull/722)
- [Pull request #630](https://github.com/Ltilak13/ubiq/pull/630)
- [Pull request #602](https://github.com/Ltilak13/ubiq/pull/602)
- [Pull request #598](https://github.com/Ltilak13/ubiq/pull/598)
- [Pull request #601](https://github.com/Ltilak13/ubiq/pull/601)
- [Pull request #633](https://github.com/Ltilak13/ubiq/pull/633)
- [Pull request #889](https://github.com/Ltilak13/ubiq/pull/889)
- [Pull request #895](https://github.com/Ltilak13/ubiq/pull/895)
- [Pull request #512](https://github.com/Ltilak13/ubiq/pull/512)
- [Pull request #507](https://github.com/Ltilak13/ubiq/pull/507)
- [Pull request #635](https://github.com/Ltilak13/ubiq/pull/635)
- [Pull request #511](https://github.com/Ltilak13/ubiq/pull/511)
- [Pull request #510](https://github.com/Ltilak13/ubiq/pull/510)
- [Pull request #508](https://github.com/Ltilak13/ubiq/pull/508)
- [Pull request #515](https://github.com/Ltilak13/ubiq/pull/515)
- [Pull request #885](https://github.com/Ltilak13/ubiq/pull/885)
- [Pull request #634](https://github.com/Ltilak13/ubiq/pull/634)
- [Pull request #883](https://github.com/Ltilak13/ubiq/pull/883)
- [Pull request #654](https://github.com/Ltilak13/ubiq/pull/654)
- [Pull request #1025](https://github.com/Ltilak13/ubiq/pull/1025)
- [Pull request #636](https://github.com/Ltilak13/ubiq/pull/636)
- [Pull request #622](https://github.com/Ltilak13/ubiq/pull/622)
- [Pull request #1029](https://github.com/Ltilak13/ubiq/pull/1029)
- [Pull request #628](https://github.com/Ltilak13/ubiq/pull/628)
- [Pull request #627](https://github.com/Ltilak13/ubiq/pull/627)
- [Pull request #723](https://github.com/Ltilak13/ubiq/pull/723)
- [Pull request #639](https://github.com/Ltilak13/ubiq/pull/639)
- [Pull request #637](https://github.com/Ltilak13/ubiq/pull/637)
- [Pull request #1024](https://github.com/Ltilak13/ubiq/pull/1024)
- [Pull request #604](https://github.com/Ltilak13/ubiq/pull/604)
- [Pull request #625](https://github.com/Ltilak13/ubiq/pull/625)
- [Pull request #682](https://github.com/Ltilak13/ubiq/pull/682)
- [Pull request #677](https://github.com/Ltilak13/ubiq/pull/677)
- [Pull request #680](https://github.com/Ltilak13/ubiq/pull/680)
- [Pull request #681](https://github.com/Ltilak13/ubiq/pull/681)
- [Pull request #679](https://github.com/Ltilak13/ubiq/pull/679)
- [Pull request #1026](https://github.com/Ltilak13/ubiq/pull/1026)
- [Pull request #640](https://github.com/Ltilak13/ubiq/pull/640)
- [Pull request #605](https://github.com/Ltilak13/ubiq/pull/605)
- [Pull request #960](https://github.com/Ltilak13/ubiq/pull/960)
- [Pull request #461](https://github.com/Ltilak13/ubiq/pull/461)
- [Pull request #509](https://github.com/Ltilak13/ubiq/pull/509)
- [Pull request #703](https://github.com/Ltilak13/ubiq/pull/703)
- [Pull request #617](https://github.com/Ltilak13/ubiq/pull/617)
- [Pull request #644](https://github.com/Ltilak13/ubiq/pull/644)
- [Pull request #615](https://github.com/Ltilak13/ubiq/pull/615)
- [Pull request #714](https://github.com/Ltilak13/ubiq/pull/714)
- [Pull request #629](https://github.com/Ltilak13/ubiq/pull/629)
- [Pull request #501](https://github.com/Ltilak13/ubiq/pull/501)
- [Pull request #1027](https://github.com/Ltilak13/ubiq/pull/1027)
- [Pull request #614](https://github.com/Ltilak13/ubiq/pull/614)
- [Pull request #1028](https://github.com/Ltilak13/ubiq/pull/1028)
- [Pull request #750](https://github.com/Ltilak13/ubiq/pull/750)
- [Pull request #600](https://github.com/Ltilak13/ubiq/pull/600)
- [Pull request #642](https://github.com/Ltilak13/ubiq/pull/642)
- [Pull request #611](https://github.com/Ltilak13/ubiq/pull/611)
- [Pull request #595](https://github.com/Ltilak13/ubiq/pull/595)
- [Pull request #596](https://github.com/Ltilak13/ubiq/pull/596)
- [Pull request #643](https://github.com/Ltilak13/ubiq/pull/643)
- [Pull request #631](https://github.com/Ltilak13/ubiq/pull/631)
- [Pull request #620](https://github.com/Ltilak13/ubiq/pull/620)
- [Pull request #708](https://github.com/Ltilak13/ubiq/pull/708)
- [Pull request #619](https://github.com/Ltilak13/ubiq/pull/619)
- [Pull request #707](https://github.com/Ltilak13/ubiq/pull/707)
- [Pull request #641](https://github.com/Ltilak13/ubiq/pull/641)
- [Pull request #606](https://github.com/Ltilak13/ubiq/pull/606)
- [Pull request #613](https://github.com/Ltilak13/ubiq/pull/613)
- [Pull request #621](https://github.com/Ltilak13/ubiq/pull/621)
- [Pull request #915](https://github.com/Ltilak13/ubiq/pull/915)
- [Pull request #903](https://github.com/Ltilak13/ubiq/pull/903)
- [Pull request #520](https://github.com/Ltilak13/ubiq/pull/520)
- [Pull request #594](https://github.com/Ltilak13/ubiq/pull/594)
- [Pull request #616](https://github.com/Ltilak13/ubiq/pull/616)
<!-- /ubiq:map -->
