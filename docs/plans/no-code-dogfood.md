---
name: no-code-dogfood
status: active
issue: 113
priority: P2
steps:
  fence-field-checks:
    issue: 66
    requires: [frontmatter-tracking/feature-records]
    checks:
      - tests/test_fences.py::test_configured_fences_check_field_names_and_count_term_uses
      - tests/test_fences.py::test_commented_fences_do_not_report_fields_or_count_terms
    pr: [168, 262]
  criterion-scenarios:
    issue: 67
    requires: [fence-field-checks, frontmatter-tracking/feature-records]
    branch: claude/amazing-knuth-c905vh-scenarios
    pr: 187
    base: claude/amazing-knuth-c905vh
    checks:
      - tests/test_criterion_scenarios.py::test_a_bound_criterion_without_a_scenario_is_e016
      - tests/test_criterion_scenarios.py::test_a_tag_that_names_no_bound_criterion_is_e016_at_the_scenario
      - tests/test_criterion_scenarios.py::test_a_passing_scenario_closes_the_criterion_issue
      - tests/test_criterion_scenarios.py::test_without_a_passing_result_the_criterion_stays_open
  release-adoption-smoke-test:
    issue: 163
    requires: [frontmatter-tracking/feature-records]
    pr: 169
    checks:
      - tests/test_smoke_release_wheel.py::test_next_steps_skip_adopted_features_and_hold_back_unmet_prerequisites
      - tests/test_smoke_release_wheel.py::test_a_wheel_missing_a_feature_record_fails_before_publishing
      - tests/test_smoke_release_wheel.py::test_one_adoption_step_advances_the_next_steps
      - tests/test_smoke_release_wheel.py::test_a_regressed_recommendation_fails_the_release
  readme-membership:
    issue: 65
    requires: [frontmatter-tracking/feature-records]
    checks:
      - tests/test_readme_composition.py::test_two_readmes_with_nested_parent
      - tests/test_readme_composition.py::test_configured_field_explicit_path_and_invalid_target
      - tests/test_readme_composition.py::test_only_managed_links_are_memberships
      - tests/test_readme_composition.py::test_overlay_membership_uses_source_location_and_overlay_line
      - tests/test_readme_composition.py::test_a_readme_with_no_managed_section_is_reported_as_missing_the_section
      - tests/test_readme_composition.py::test_historical_readmes_are_exempt_from_membership
      - tests/test_readme_composition.py::test_collapsed_readme_section_uses_the_same_checks
    pr: 167
  readme-generation:
    issue: 173
    requires: [readme-membership]
    scenario: true
    branch: claude/brave-fermi-w3v31i-ncd-readme-generation-v2
    base: claude/brave-fermi-w3v31i-ncd-candidate-scope-review-v2
    pr: 802
    checks:
      - tests/test_readme_generation.py::test_maps_previews_then_writes_only_the_managed_section
      - tests/test_readme_generation.py::test_generation_is_idempotent
      - tests/test_readme_generation.py::test_a_collapsed_section_reports_a_missing_member_and_a_stale_value
      - tests/test_readme_generation.py::test_a_stale_field_link_outside_the_markers_is_reported
      - tests/test_readme_generation.py::test_a_claim_links_to_a_goal_criterion
      - tests/test_readme_generation.py::test_criteria_that_assess_each_other_are_one_reported_cycle
  relationship-navigation:
    issue: 174
    requires: [frontmatter-tracking/feature-records]
    pr: [263, 271]
    checks:
      - tests/test_related.py::test_forward_and_inverse_lookup_and_moving_the_feature
      - tests/test_related.py::test_a_stale_related_view_names_the_view_and_declaration_and_passes_after_regeneration
  scoped-record-maps:
    issue: 218
    priority: P1
    requires: [relationship-navigation]
    branch: step-scoped-record-maps
    base: mermaid-finish
    scenario: true
    checks:
      - tests/test_dogfood_diagrams.py::test_dogfood_diagrams_match_records
      - tests/test_dogfood_diagrams.py::test_a_plan_with_no_prerequisites_is_reported_empty_and_not_generated
      - tests/test_dogfood_diagrams.py::test_empty_selection_is_reported_and_writes_no_diagram
      - tests/test_dogfood_diagrams.py::test_preview_lists_each_view_and_writes_nothing_without_write
      - tests/test_dogfood_diagrams.py::test_release_inclusion_reads_squash_subjects_and_not_longer_numbers
      - tests/test_dogfood_diagrams.py::test_release_inclusion_reads_subject_lines_reachable_from_the_tag_only
      - tests/test_dogfood_diagrams.py::test_a_missing_tag_is_an_error_and_a_shallow_clone_is_unknown
      - tests/test_dogfood_diagrams.py::test_maps_release_with_a_missing_tag_exits_non_zero
      - tests/test_dogfood_diagrams.py::test_a_malformed_preset_is_e008_in_check_and_maps
      - tests/test_dogfood_diagrams.py::test_a_map_in_a_plan_without_steps_names_the_missing_steps
      - tests/test_dogfood_diagrams.py::test_a_single_link_or_a_flat_list_of_steps_stays_a_list
      - tests/test_dogfood_diagrams.py::test_a_preset_without_the_chain_edge_kinds_still_selects_its_views
      - tests/test_dogfood_diagrams.py::test_a_criterion_needs_a_feature_that_cites_a_check
      - tests/test_dogfood_diagrams.py::test_a_plan_map_draws_the_implementing_pull_requests
    review:
      by: Ltilak13
      note: >-
        On GitHub's Mermaid viewer, a click target with an absolute URL opens it: the
        restate-criteria node of the plan map opened issue 186. A relative click target
        does not: the feature-planning node of the AC6 map resolved against
        viewscreen.githubusercontent.com and returned 404. The Markdown link list under
        each map is the navigation that works on GitHub.
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
      untestable: GitHub renders Mermaid in its hosted viewer, which no repository test can run.
    pr: [220, 246, 264]
    edits:
      - test: tests/test_dogfood_diagrams.py::test_a_criterion_needs_a_feature_that_cites_a_check
        why: "now passes the Index alone to select_goal, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
  map-link-targets:
    issue: 221
    requires: [scoped-record-maps]
    checks:
      - tests/test_dogfood_diagrams.py::test_pilot_map_links_are_the_diagram_click_targets
      - tests/test_dogfood_diagrams.py::test_goal_check_targets_link_to_the_anchor_line
      - tests/test_dogfood_diagrams.py::test_plan_targets_give_each_prerequisite_node_its_own_plan_link
    pr: [225, 264, 265]
    edits:
      - test: tests/test_dogfood_diagrams.py::test_pilot_map_links_are_the_diagram_click_targets
        why: "now reads the plans of docs/plans/done too (done-plans-aside), so their maps are still checked; assertions unchanged"
  candidate-scope-review:
    issue: 219
    priority: P1
    requires: [frontmatter-tracking/feature-records]
    scenario: true
    branch: claude/brave-fermi-w3v31i-ncd-candidate-scope-review-v2
    base: main
    pr: 803
    checks:
      - tests/test_scope_review.py::test_each_candidate_lists_uses_owners_and_the_repeated_text
      - tests/test_scope_review.py::test_missing_evidence_is_marked_unavailable_with_a_reason
      - tests/test_scope_review.py::test_a_candidate_names_the_defined_terms_it_resembles
      - tests/test_scope_review.py::test_the_report_is_identical_on_every_run_and_needs_no_credentials
      - tests/test_scope_review.py::test_discovery_advises_and_a_broken_declaration_fails_the_check
    review:
      by: Ltilak13
      note: >-
        The classification checklist in docs/guide.md#review-a-candidates-scope and its worked example
        hold, where the reusable unit is the repeated paragraph, not the token. Adopted:
        `ubiq terms --candidates --scope` and its advisory CI step. Staged: a README-level link from
        the scorecard row to the report output. Deferred: promoting any candidate on volume alone.
      at: 228c275600be628be2bcb9bbbe26877ca1671d69
      date: 2026-12-16
  starter:
    issue: 111
    priority: P1
    requires: [release-adoption-smoke-test, scoped-record-maps, candidate-scope-review]
    branch: claude/brave-fermi-w3v31i-ncd-starter
    base: claude/brave-fermi-w3v31i-ncd-scope-review-record-v2
    pr: 822
  cli-spec-slice:
    requires: [readme-membership]
    branch: claude/brave-fermi-w3v31i-ncd-cli-spec-slice-v2
    base: claude/brave-fermi-w3v31i-ncd-readme-generation-v2
    pr: 801
    checks:
      - tests/test_markdown_specs.py::test_every_scenario_of_the_readme_membership_spec_passes
    issue: 647
  no-code-authoring-proof:
    requires: [cli-spec-slice]
    branch: claude/brave-fermi-w3v31i-ncd-no-code-authoring-proof
    base: claude/brave-fermi-w3v31i-ncd-starter
    pr: 821
    checks:
      - tests/test_readme_composition.py::test_a_readme_with_no_managed_section_is_reported_as_missing_the_section
    issue: 648
  inventory-change-decision:
    requires: []
    branch: claude/brave-fermi-w3v31i-ncd-inventory-change-from-markdown-decision
    base: main
    pr: 809
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision markdown-example-runner by merging pull request 809."
      at: 82830e95905d7a1ee12b8d915fb88f0221d037e4
      date: 2026-12-17
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  inventory-change-from-markdown:
    issue: 213
    requires: [inventory-change-decision]
    branch: claude/brave-fermi-w3v31i-ncd-inventory-change-from-markdown-build
    base: claude/brave-fermi-w3v31i-ncd-inventory-change-from-markdown-prototype
    pr: 817
    checks:
      - tests/test_inventory_examples.py::test_the_table_runs_against_the_service_and_agrees_with_its_requirement
      - tests/test_inventory_examples.py::test_the_unit_tests_of_the_runner_and_the_generator_pass
      - tests/test_inventory_examples.py::test_the_generated_feature_is_parsed_and_run_by_cucumber_with_every_step_passing
      - tests/test_inventory_examples.py::test_a_changed_requirement_sentence_and_a_faulty_rewrite_fail_the_examples
  tracking-proof:
    issue: 649
    requires: [frontmatter-tracking/mermaid-blocks, cli-spec-slice]
    branch: claude/brave-fermi-w3v31i-ncd-tracking-proof
    base: claude/brave-fermi-w3v31i-ncd-no-code-authoring-proof
    pr: 820
  reusable-issue-sync:
    issue: 112
    requires: [tracking-proof, starter]
  constant-field-warning:
    requires: []
    pr: 522
    checks:
      - tests/test_constant_fields.py::test_a_field_with_one_value_in_every_record_that_sets_it_warns_at_the_first
      - tests/test_constant_fields.py::test_a_field_with_two_values_or_set_by_one_record_does_not_warn
      - tests/test_constant_fields.py::test_a_field_whose_schema_fixes_its_value_does_not_warn
      - tests/test_constant_fields.py::test_a_nested_field_counts_each_file_as_one_record
  field-readers:
    requires: [constant-field-warning]
    branch: claude/no-code-field-readers
    base: claude/no-code-constant-field-warning
    pr: 523
    checks:
      - tests/test_field_readers.py::test_every_field_with_a_symbol_or_people_reader_passes
      - tests/test_field_readers.py::test_a_field_with_no_reader_fails_at_its_line_in_the_schema
      - tests/test_field_readers.py::test_a_reader_that_names_no_symbol_fails
      - tests/test_field_readers.py::test_a_schema_that_declares_no_readers_is_not_checked
      - tests/test_field_readers.py::test_a_nested_field_takes_the_readers_of_the_field_that_contains_it
      - tests/test_field_readers.py::test_the_feature_schema_names_a_reader_for_every_field
    edits:
      - test: tests/test_field_readers.py::test_the_feature_schema_names_a_reader_for_every_field
        why: "Decision 0040 moves the module this test reads into `ubiq.tracking`; only the import or path changed."
  policy-lookups-decision:
    requires: []
    branch: claude/sharp-bohr-i5561b-resolvers-decision
    base: claude/sharp-bohr-i5561b-map-edges
    pr: 760
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision named-policy-lookups by merging pull request 760."
      at: 6d3912a8f10bb40504640334ffa985e58f189da6
      date: 2026-12-16
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  named-policy-lookups:
    requires: [policy-lookups-decision]
    branch: claude/sharp-bohr-i5561b-resolvers
    base: claude/sharp-bohr-i5561b-resolvers-decision
    pr: 761
    checks:
      - tests/test_kinds.py::test_every_policy_names_its_lookups_from_the_closed_set
  vale-vocabulary-decision:
    requires: []
    branch: claude/brave-fermi-w3v31i-ncd-vale-vocabulary-export-decision
    base: main
    pr: 806
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision vale-vocabulary by merging pull request 806."
      at: 74e0376fbeb8745c30274358f2ab915095331f87
      date: 2026-12-18
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  vale-vocabulary-export:
    issue: 650
    requires: [vale-vocabulary-decision]
    branch: claude/brave-fermi-w3v31i-ncd-vale-vocabulary-export-build
    base: claude/brave-fermi-w3v31i-ncd-vale-vocabulary-export-prototype
    pr: [805, 816]
    checks:
      - tests/test_vale_export.py::test_a_use_instead_word_that_is_an_alias_or_term_is_reported
      - tests/test_vale_export.py::test_a_use_instead_word_that_two_records_list_is_reported_once_whatever_its_case
      - tests/test_vale_ci.py::test_one_file_pins_vale_and_no_script_names_a_version_or_checksum_of_its_own
      - tests/test_vale_ci.py::test_the_vale_job_runs_the_script_on_the_top_of_a_stack_after_ubiq_check
      - tests/test_vale_ci.py::test_the_ini_runs_the_generated_style_on_live_docs_and_the_hedging_style_on_the_spec
  maps-pre-commit:
    requires: []
    pr: 525
    checks:
      - tests/test_pre_commit_config.py::test_commits_rewrite_stale_record_maps_before_ubiq_check
      - tests/test_pre_commit_config.py::test_ci_fails_on_a_stale_record_map
      - tests/test_pre_commit_config.py::test_the_hook_rewrites_a_stale_map_that_the_ci_command_reports
  evidence-anchor-hash:
    requires: []
    pr: 524
    checks:
      - tests/test_integrity.py::test_the_anchored_paragraph_is_the_run_of_lines_around_the_anchor_that_are_not_blank
      - tests/test_integrity.py::test_an_edit_outside_the_anchored_paragraph_is_not_drift
      - tests/test_integrity.py::test_an_edit_inside_the_anchored_paragraph_is_drift_that_names_the_new_digest
      - tests/test_integrity.py::test_ubiq_check_never_refreshes_the_digest
  skill-requirements-decision:
    requires: []
    branch: claude/requires-provides
    base: main
    pr: 764
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision skill-requirements by merging pull request 764."
      at: b9d034c1c43942295a7b4de1de6de8295ff8ace0
      date: 2026-12-19
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  skill-requirements:
    requires: [skill-requirements-decision]
    branch: claude/epic-franklin-146d26-skill-requirements
    base: claude/requires-provides
    pr: 920
    checks:
      - tests/test_preconditions.py::test_a_caller_that_does_not_reach_the_provider_is_e024_at_the_caller
      - tests/test_preconditions.py::test_a_caller_that_also_uses_the_provider_passes
      - tests/test_preconditions.py::test_the_provider_may_be_reached_through_another_skill
      - tests/test_preconditions.py::test_a_caller_that_provides_or_needs_the_precondition_passes
      - tests/test_preconditions.py::test_a_route_edge_does_not_carry_a_precondition
      - tests/test_preconditions.py::test_a_precondition_no_record_provides_is_e024_at_the_skill_that_needs_it
      - tests/test_preconditions.py::test_a_precondition_two_records_provide_is_e024_at_each
      - tests/test_preconditions.py::test_a_precondition_that_nothing_needs_is_w031
      - tests/test_preconditions.py::test_a_need_must_name_a_precondition_record
      - tests/test_preconditions.py::test_provided_by_must_name_an_edge
  repeated-steps-decision:
    requires: []
    branch: docs/repeated-steps-decision
    base: main
    pr: 905
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision repeated-steps by merging pull request 905."
      at: ef20753a887fd491ed18fb2e48d3ff3b6c6179e9
      date: 2026-12-19
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  repeated-steps:
    requires: [repeated-steps-decision]
    branch: claude/epic-franklin-146d26-repeated-steps
    base: docs/repeated-steps-decision
    pr: 918
    checks:
      - tests/test_repeated_steps.py::test_a_shared_first_step_is_reported_at_the_first_scenario
      - tests/test_repeated_steps.py::test_scenarios_that_differ_are_not_reported
      - tests/test_repeated_steps.py::test_a_shared_when_step_is_not_reported
      - tests/test_repeated_steps.py::test_an_outline_step_with_a_placeholder_ends_the_shared_run
      - tests/test_repeated_steps.py::test_a_feature_is_reported_in_place_of_its_rules
      - tests/test_repeated_steps.py::test_a_rule_with_its_own_background_is_checked_on_its_own
      - tests/test_repeated_steps.py::test_gherkin_fences_in_markdown_form_one_feature_with_their_own_lines
      - tests/test_repeated_steps.py::test_check_reports_w032_in_selected_files_without_sync
      - tests/test_repeated_steps.py::test_without_the_gherkin_extra_nothing_is_reported
---

# Plan: no-code dogfood

This plan sequences issue #113: prove the no-code workflow in ubiq before
packaging it for other repositories. The [no-code specs goal](../goals/no-code-spec-goal.md)
owns the outcome and the acceptance criteria. This record owns the order, the
blockers, and the branch and pull request of each step, so an agent can check out
the repository and pick up the next step.

The plan is `active`: `ubiq sync github` creates issues for the steps that have none as
sub-issues of #113.

## Steps

Three steps this plan depends on are defined once, in the
[frontmatter tracking plan](done/frontmatter-tracking.md), and required here by their
qualified names: `frontmatter-tracking/plan-records` added this plan (#124),
`frontmatter-tracking/feature-records` modeled the features (#70), and
`frontmatter-tracking/mermaid-blocks` is the generated Mermaid drift check (#59).

- `fence-field-checks`: field and term names inside configured fenced blocks (#66), which
  the scenario binding builds on.
- `criterion-scenarios`: goal criteria accepted by tagged Gherkin scenarios and met only
  when those scenarios pass on `main`; the composable knowledge goal is the pilot (#67).
- `restate-criteria` moved to plan [restate-and-split](restate-and-split.md) with its issue (#186).
- `release-adoption-smoke-test`: install the built wheel and verify that `ubiq plan --next`
  advances after one adoption step (#163).
- `readme-membership`: the README membership check (#65). It needs the feature
  relationships and can proceed independently of the Mermaid check.
  The issue's "field names as terms" section is out of scope: it stays with #63,
  which lets a field link declare its frontmatter field.
- `readme-generation`: generate the managed feature list from checked frontmatter after
  the membership checks ship (#173).
- `relationship-navigation`: use fixture feature and release records to check both ways
  through one declared relationship. Check lookup behavior separately from diagram or list
  drift. This follow-up supports AC10 of the [composable knowledge goal](../goals/composable-knowledge-goal.md#acceptance-evidence) (#174).
- `scoped-record-maps`: select navigable plan and goal views from checked relationships.
  Establish placement and link behavior in Ubiq before reusing the views elsewhere (#218).
  The result is recorded in [the map placement decision](../decisions/0006-record-map-placement.md).
  Release inclusion (decided by implementer): `ubiq maps --release <tag>` finds a step's
  merge commit in local history by GitHub's merge or squash subject for its `pr`, and
  reports `unknown` when the full history or that commit is missing. A tag that does
  not exist is an error.
  Map threshold (decided by implementer): following decision 0006 and #218, a plan view
  needs a step that waits on two steps or that two steps wait on, or a chain of three
  steps; a criterion view needs a supporting feature that cites a check. A single
  prerequisite or a flat list stays a list. Eligibility uses the whole selection, before
  a preset's `edges` scope it. Each plan map also draws the pull
  requests its steps record in `pr`, as #218's selection table asks.
- `map-link-targets`: derive the link list under each generated map from the same resolved
  node targets as the diagram (#221).
- `candidate-scope-review`: combine repeated names with overlap evidence to review the
  boundary of a term, rule, procedure, or workflow before promoting it (#219).
- `starter`: ship the versioned goal and feature starter (#111) once its prerequisites
  pass, and try it on a second repository. It comes before the tracking proof
  so that an outside adoption tests the record shapes while they are still cheap to change.
  Choose which records get a map by the [map coverage decision](../decisions/0020-record-map-coverage.md).
  In a shared skill collection and an application, record time to the first useful finding,
  the effort to maintain a later change, and whether the maintainer keeps the checks enabled
  after several real pull requests. Include the agentless commands used in each pilot.
- `cli-spec-slice`: convert one real CLI behavior and its acceptance scenarios into a
  Markdown spec, with the README membership check as the first slice. Reuse a test
  binding that builds a small repository, runs `ubiq check`, and asserts the diagnostic
  and exit status in CI. Lower-level Python tests keep the parser and engine edge cases.
- `no-code-authoring-proof`: change the expected behavior in the spec first. Capture the
  new scenario failing against the old CLI and passing after the change, and cite both CI
  runs on the criterion. Where the engine already supports the rule declaratively, also
  show a rule change that takes effect through records alone.
- `tracking-proof`: a documentation and tracking pull request that changes the feature
  summary and prerequisite through records. Show CI flagging the stale README and Mermaid
  views, refresh both, and verify the checks pass without Python or workflow edits. Record
  a reviewed assessment and verify that the linked issue closes on merge, and capture a
  case where missing review leaves the issue open.
- `reusable-issue-sync`: make the issue sync reusable in consumer repositories (#112),
  using what the starter and the tracking proof found.
- `constant-field-warning`: `ubiq check` warns when a schema field has the same value
  in every record that sets it, because the field holds no information. A field that
  fewer than two records set is exempt. This is the first part of AC11.
  Records and fixed values (decided by implementer): each bound file is one record, so
  two steps of one plan that share a value count once, and a field whose schema allows
  one value (`const` or a one-item `enum`) is exempt, because setting it is the
  information. The fields W018 reports in this repository are listed in
  `tests/test_unrouted_steps.py`, so a new one fails the tests until it is added.
- `field-readers`: each schema property names its readers in its `x-ubiq` annotation,
  as symbol IDs or `people` for a field that only people read. `ubiq check` reports a
  property with no reader and a reader that names no symbol. A declared reader does not
  prove that the code reads the field; a scenario that covers the reader does. Change
  the schemas by the [schema change workflow](../schema-workflow.md). This completes AC11.
  Scope (decided by implementer): the check is opt-in per schema, so a schema that names
  one reader must name one for every field, and a nested field takes the readers of the
  field that contains it. The feature schema names its readers first, because its
  readers in `plan.py` and `sync.py` have symbol records. The other schemas wait on
  symbol records for the modules that read them, and on the `yaml-schemas` step of the
  [schema authoring plan](schema-authoring.md), which rewrites every schema file.
- `vale-vocabulary-export`: export the vocabulary as Vale rules, for AC5. AC5 tracks #68. Terms
  and aliases, read from glossary records and overlays, become Vale's accept list. A
  new `use_instead` glossary field lists the words that prose replaces with the term,
  and each becomes a substitution rule. Which styles run on which files stays in
  `.vale.ini`. Then run Vale on Ubiq's own prose, which closes the rationale gap in AC1.
  A part-of-speech field waits until a check reads it, as AC11 requires.
- `maps-pre-commit`: a pre-commit hook runs `ubiq maps --write`, so a stale map is
  rewritten instead of reported, as the [fact homes policy](../policies/fact-homes.md)
  says for derived sections. CI still fails on a stale map, for AC8.
- `evidence-anchor-hash`: an evidence `sha256` covers the paragraph that holds its
  `anchor`, not the whole file. An edit elsewhere in the file no longer reports E010,
  so the drift error means the supporting text changed and needs review. The hash is
  never refreshed automatically.
  Paragraph (decided by implementer): the run of lines around the first occurrence of
  the anchor that are not blank, joined with newlines, so a file with no blank lines,
  such as a JSON schema, is still hashed whole. The drift error names the paragraph's
  current digest for the reviewer to record.
- `skill-requirements-decision`: the owner accepts or changes
  [decision 0037](../decisions/0037-skill-requirements.md) by merging its pull request.
- `skill-requirements`: a skill overlay declares `needs` and `provides` precondition
  terms, and `ubiq check` reports a precondition with no provider or two, and an invoke or
  include edge whose caller neither provides nor needs a precondition of its target and
  does not reach its provider (E024). A provider that nothing needs is W031. The
  [preconditions](../spec.md#preconditions) section of the spec owns the rule.
  Field name (decided by implementer): `needs`, not `requires`, because a plan step's and a
  feature's `requires` is already an acyclic edge between records of one namespace.
- `repeated-steps-decision`: The owner accepts [decision 0041](../decisions/0041-repeated-steps.md)
  by merging its pull request.
- `repeated-steps`: `ubiq check` warns when every scenario of a feature or rule starts
  with the same context steps, in `.feature` files and in `gherkin` fences in Markdown.

### Inventory change from Markdown

Use the [inventory application](../../examples/inventory/README.md) to demonstrate
AC10 of the [no-code specs goal](../goals/no-code-spec-goal.md#editing-software-through-markdown).
Issue #213 tracks this application exercise. It can proceed alongside the CLI exercise.
Start each case with a human editing one Markdown record.

| Change | Evidence to capture |
| --- | --- |
| Bug fix | Seed a double-restock defect. Add a regression example to the existing record. Show it failing on the old service and passing after the implementation is regenerated from the declared rule. |
| Policy change | Specify that a second release returns `already_released` and still leaves five units available. Show the old behavior failing and the generated change passing. A deliberately faulty implementation that returns the right error and restores stock again must fail, even with refreshed evidence or a matching generated test. |
| New feature | Add a feature example and typed dependencies in frontmatter. Show how they select new and affected existing checks. Exercise a missing dependency, an unsupported binding, and conflicting expectations. Each failure identifies the Markdown location and leaves derived files intact. |

For the bug fix, identify the declared rule, the local generator or interpreter,
and the implementation it owns. From the Markdown change, demonstrate the fix
with agent assistance disabled. For the dependency case, remove the link that
selects the stock check while its rule still applies. Report the missing check
or exercise the service and catch the double restock. Record which checks were
expected and which actually ran.

Capture reproducible commands, the generated diff, and expected and actual
outcomes. Run generation and verification with model access disabled and no
agent process. A repeated generation run from the same inputs produces no
further changes. The CI check executes the approved examples against the
service independently of the generated assertions.

## How to read the steps

`requires` names the steps that must finish first; `<plan>/<step>` names a step of
another plan. `pr` is the pull request that
implements the step, once it is open. Workflow status is not stored here: an open pull
request means the step is in review, and a merged one means it is done. Record the current
blocker, next action, and evidence for a step in the pull request that changes them.

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. The links below the
diagram open the tracked steps and prerequisite plans. Refresh this view with
`ubiq maps --write` (without `--write` it only previews).

<!-- ubiq:map preset=plan-prerequisites base=2fde5a7f3846 -->
```mermaid
flowchart LR
  accTitle: Which no-code-dogfood steps wait on which?
  accDescr {
    no-code-dogfood has 28 steps.
    No prerequisites: constant-field-warning, evidence-anchor-hash, inventory-change-decision, maps-pre-commit, policy-lookups-decision, repeated-steps-decision, skill-requirements-decision and vale-vocabulary-decision.
    Waiting only on other plans, for frontmatter-tracking/feature-records: candidate-scope-review, fence-field-checks, readme-membership, relationship-navigation and release-adoption-smoke-test.
    cli-spec-slice waits on readme-membership.
    criterion-scenarios waits on fence-field-checks and frontmatter-tracking/feature-records.
    field-readers waits on constant-field-warning.
    inventory-change-from-markdown waits on inventory-change-decision.
    map-link-targets waits on scoped-record-maps.
    named-policy-lookups waits on policy-lookups-decision.
    no-code-authoring-proof waits on cli-spec-slice.
    readme-generation waits on readme-membership.
    repeated-steps waits on repeated-steps-decision.
    reusable-issue-sync waits on starter and tracking-proof.
    scoped-record-maps waits on relationship-navigation.
    skill-requirements waits on skill-requirements-decision.
    starter waits on candidate-scope-review, release-adoption-smoke-test and scoped-record-maps.
    tracking-proof waits on cli-spec-slice and frontmatter-tracking/mermaid-blocks.
    vale-vocabulary-export waits on vale-vocabulary-decision.
    Nothing waits on criterion-scenarios, evidence-anchor-hash, field-readers, inventory-change-from-markdown, map-link-targets, maps-pre-commit, named-policy-lookups, no-code-authoring-proof, readme-generation, repeated-steps, reusable-issue-sync, skill-requirements and vale-vocabulary-export.
    Implemented by pull requests: candidate-scope-review (#803), cli-spec-slice (#801), constant-field-warning (#522), criterion-scenarios (#187), evidence-anchor-hash (#524), fence-field-checks (#168), fence-field-checks (#262), field-readers (#523), inventory-change-decision (#809), inventory-change-from-markdown (#817), map-link-targets (#225), map-link-targets (#264), map-link-targets (#265), maps-pre-commit (#525), named-policy-lookups (#761), no-code-authoring-proof (#821), policy-lookups-decision (#760), readme-generation (#802), readme-membership (#167), relationship-navigation (#263), relationship-navigation (#271), release-adoption-smoke-test (#169), repeated-steps (#918), repeated-steps-decision (#905), scoped-record-maps (#220), scoped-record-maps (#246), scoped-record-maps (#264), skill-requirements (#920), skill-requirements-decision (#764), starter (#822), tracking-proof (#820), vale-vocabulary-decision (#806), vale-vocabulary-export (#805) and vale-vocabulary-export (#816).
  }
  ext_1["frontmatter-tracking/feature-records"]
  ext_2["frontmatter-tracking/mermaid-blocks"]
  step_1["candidate-scope-review (#35;219)"]
  step_2["cli-spec-slice (#35;647)"]
  step_3["constant-field-warning"]
  step_4["criterion-scenarios (#35;67)"]
  step_5["evidence-anchor-hash"]
  step_6["fence-field-checks (#35;66)"]
  step_7["field-readers"]
  step_8["inventory-change-decision"]
  step_9["inventory-change-from-markdown (#35;213)"]
  step_10["map-link-targets (#35;221)"]
  step_11["maps-pre-commit"]
  step_12["named-policy-lookups"]
  step_13["no-code-authoring-proof (#35;648)"]
  step_14["policy-lookups-decision"]
  step_15["readme-generation (#35;173)"]
  step_16["readme-membership (#35;65)"]
  step_17["relationship-navigation (#35;174)"]
  step_18["release-adoption-smoke-test (#35;163)"]
  step_19["repeated-steps"]
  step_20["repeated-steps-decision"]
  step_21["reusable-issue-sync (#35;112)"]
  step_22["scoped-record-maps (#35;218)"]
  step_23["skill-requirements"]
  step_24["skill-requirements-decision"]
  step_25["starter (#35;111)"]
  step_26["tracking-proof (#35;649)"]
  step_27["vale-vocabulary-decision"]
  step_28["vale-vocabulary-export (#35;650)"]
  pr_803["Pull request #35;803"]
  pr_801["Pull request #35;801"]
  pr_522["Pull request #35;522"]
  pr_187["Pull request #35;187"]
  pr_524["Pull request #35;524"]
  pr_168["Pull request #35;168"]
  pr_262["Pull request #35;262"]
  pr_523["Pull request #35;523"]
  pr_809["Pull request #35;809"]
  pr_817["Pull request #35;817"]
  pr_225["Pull request #35;225"]
  pr_264["Pull request #35;264"]
  pr_265["Pull request #35;265"]
  pr_525["Pull request #35;525"]
  pr_761["Pull request #35;761"]
  pr_821["Pull request #35;821"]
  pr_760["Pull request #35;760"]
  pr_802["Pull request #35;802"]
  pr_167["Pull request #35;167"]
  pr_263["Pull request #35;263"]
  pr_271["Pull request #35;271"]
  pr_169["Pull request #35;169"]
  pr_918["Pull request #35;918"]
  pr_905["Pull request #35;905"]
  pr_220["Pull request #35;220"]
  pr_246["Pull request #35;246"]
  pr_920["Pull request #35;920"]
  pr_764["Pull request #35;764"]
  pr_822["Pull request #35;822"]
  pr_820["Pull request #35;820"]
  pr_806["Pull request #35;806"]
  pr_805["Pull request #35;805"]
  pr_816["Pull request #35;816"]
  ext_1 --> step_1
  step_16 --> step_2
  step_6 --> step_4
  ext_1 --> step_4
  ext_1 --> step_6
  step_3 --> step_7
  step_8 --> step_9
  step_22 --> step_10
  step_14 --> step_12
  step_2 --> step_13
  step_16 --> step_15
  ext_1 --> step_16
  ext_1 --> step_17
  ext_1 --> step_18
  step_20 --> step_19
  step_25 --> step_21
  step_26 --> step_21
  step_17 --> step_22
  step_24 --> step_23
  step_1 --> step_25
  step_18 --> step_25
  step_22 --> step_25
  step_2 --> step_26
  ext_2 --> step_26
  step_27 --> step_28
  step_1 -->|implemented by| pr_803
  step_2 -->|implemented by| pr_801
  step_3 -->|implemented by| pr_522
  step_4 -->|implemented by| pr_187
  step_5 -->|implemented by| pr_524
  step_6 -->|implemented by| pr_168
  step_6 -->|implemented by| pr_262
  step_7 -->|implemented by| pr_523
  step_8 -->|implemented by| pr_809
  step_9 -->|implemented by| pr_817
  step_10 -->|implemented by| pr_225
  step_10 -->|implemented by| pr_264
  step_10 -->|implemented by| pr_265
  step_11 -->|implemented by| pr_525
  step_12 -->|implemented by| pr_761
  step_13 -->|implemented by| pr_821
  step_14 -->|implemented by| pr_760
  step_15 -->|implemented by| pr_802
  step_16 -->|implemented by| pr_167
  step_17 -->|implemented by| pr_263
  step_17 -->|implemented by| pr_271
  step_18 -->|implemented by| pr_169
  step_19 -->|implemented by| pr_918
  step_20 -->|implemented by| pr_905
  step_22 -->|implemented by| pr_220
  step_22 -->|implemented by| pr_246
  step_22 -->|implemented by| pr_264
  step_23 -->|implemented by| pr_920
  step_24 -->|implemented by| pr_764
  step_25 -->|implemented by| pr_822
  step_26 -->|implemented by| pr_820
  step_27 -->|implemented by| pr_806
  step_28 -->|implemented by| pr_805
  step_28 -->|implemented by| pr_816
  click ext_1 "done/frontmatter-tracking.md"
  click ext_2 "done/frontmatter-tracking.md"
  click step_1 "https://github.com/Ltilak13/ubiq/issues/219"
  click step_2 "https://github.com/Ltilak13/ubiq/issues/647"
  click step_4 "https://github.com/Ltilak13/ubiq/issues/67"
  click step_6 "https://github.com/Ltilak13/ubiq/issues/66"
  click step_9 "https://github.com/Ltilak13/ubiq/issues/213"
  click step_10 "https://github.com/Ltilak13/ubiq/issues/221"
  click step_13 "https://github.com/Ltilak13/ubiq/issues/648"
  click step_15 "https://github.com/Ltilak13/ubiq/issues/173"
  click step_16 "https://github.com/Ltilak13/ubiq/issues/65"
  click step_17 "https://github.com/Ltilak13/ubiq/issues/174"
  click step_18 "https://github.com/Ltilak13/ubiq/issues/163"
  click step_21 "https://github.com/Ltilak13/ubiq/issues/112"
  click step_22 "https://github.com/Ltilak13/ubiq/issues/218"
  click step_25 "https://github.com/Ltilak13/ubiq/issues/111"
  click step_26 "https://github.com/Ltilak13/ubiq/issues/649"
  click step_28 "https://github.com/Ltilak13/ubiq/issues/650"
  click pr_803 "https://github.com/Ltilak13/ubiq/pull/803"
  click pr_801 "https://github.com/Ltilak13/ubiq/pull/801"
  click pr_522 "https://github.com/Ltilak13/ubiq/pull/522"
  click pr_187 "https://github.com/Ltilak13/ubiq/pull/187"
  click pr_524 "https://github.com/Ltilak13/ubiq/pull/524"
  click pr_168 "https://github.com/Ltilak13/ubiq/pull/168"
  click pr_262 "https://github.com/Ltilak13/ubiq/pull/262"
  click pr_523 "https://github.com/Ltilak13/ubiq/pull/523"
  click pr_809 "https://github.com/Ltilak13/ubiq/pull/809"
  click pr_817 "https://github.com/Ltilak13/ubiq/pull/817"
  click pr_225 "https://github.com/Ltilak13/ubiq/pull/225"
  click pr_264 "https://github.com/Ltilak13/ubiq/pull/264"
  click pr_265 "https://github.com/Ltilak13/ubiq/pull/265"
  click pr_525 "https://github.com/Ltilak13/ubiq/pull/525"
  click pr_761 "https://github.com/Ltilak13/ubiq/pull/761"
  click pr_821 "https://github.com/Ltilak13/ubiq/pull/821"
  click pr_760 "https://github.com/Ltilak13/ubiq/pull/760"
  click pr_802 "https://github.com/Ltilak13/ubiq/pull/802"
  click pr_167 "https://github.com/Ltilak13/ubiq/pull/167"
  click pr_263 "https://github.com/Ltilak13/ubiq/pull/263"
  click pr_271 "https://github.com/Ltilak13/ubiq/pull/271"
  click pr_169 "https://github.com/Ltilak13/ubiq/pull/169"
  click pr_918 "https://github.com/Ltilak13/ubiq/pull/918"
  click pr_905 "https://github.com/Ltilak13/ubiq/pull/905"
  click pr_220 "https://github.com/Ltilak13/ubiq/pull/220"
  click pr_246 "https://github.com/Ltilak13/ubiq/pull/246"
  click pr_920 "https://github.com/Ltilak13/ubiq/pull/920"
  click pr_764 "https://github.com/Ltilak13/ubiq/pull/764"
  click pr_822 "https://github.com/Ltilak13/ubiq/pull/822"
  click pr_820 "https://github.com/Ltilak13/ubiq/pull/820"
  click pr_806 "https://github.com/Ltilak13/ubiq/pull/806"
  click pr_805 "https://github.com/Ltilak13/ubiq/pull/805"
  click pr_816 "https://github.com/Ltilak13/ubiq/pull/816"
```

**Open the records**

- [frontmatter-tracking/feature-records](done/frontmatter-tracking.md)
- [frontmatter-tracking/mermaid-blocks](done/frontmatter-tracking.md)
- [candidate-scope-review (#219)](https://github.com/Ltilak13/ubiq/issues/219)
- [cli-spec-slice (#647)](https://github.com/Ltilak13/ubiq/issues/647)
- [criterion-scenarios (#67)](https://github.com/Ltilak13/ubiq/issues/67)
- [fence-field-checks (#66)](https://github.com/Ltilak13/ubiq/issues/66)
- [inventory-change-from-markdown (#213)](https://github.com/Ltilak13/ubiq/issues/213)
- [map-link-targets (#221)](https://github.com/Ltilak13/ubiq/issues/221)
- [no-code-authoring-proof (#648)](https://github.com/Ltilak13/ubiq/issues/648)
- [readme-generation (#173)](https://github.com/Ltilak13/ubiq/issues/173)
- [readme-membership (#65)](https://github.com/Ltilak13/ubiq/issues/65)
- [relationship-navigation (#174)](https://github.com/Ltilak13/ubiq/issues/174)
- [release-adoption-smoke-test (#163)](https://github.com/Ltilak13/ubiq/issues/163)
- [reusable-issue-sync (#112)](https://github.com/Ltilak13/ubiq/issues/112)
- [scoped-record-maps (#218)](https://github.com/Ltilak13/ubiq/issues/218)
- [starter (#111)](https://github.com/Ltilak13/ubiq/issues/111)
- [tracking-proof (#649)](https://github.com/Ltilak13/ubiq/issues/649)
- [vale-vocabulary-export (#650)](https://github.com/Ltilak13/ubiq/issues/650)
- [Pull request #803](https://github.com/Ltilak13/ubiq/pull/803)
- [Pull request #801](https://github.com/Ltilak13/ubiq/pull/801)
- [Pull request #522](https://github.com/Ltilak13/ubiq/pull/522)
- [Pull request #187](https://github.com/Ltilak13/ubiq/pull/187)
- [Pull request #524](https://github.com/Ltilak13/ubiq/pull/524)
- [Pull request #168](https://github.com/Ltilak13/ubiq/pull/168)
- [Pull request #262](https://github.com/Ltilak13/ubiq/pull/262)
- [Pull request #523](https://github.com/Ltilak13/ubiq/pull/523)
- [Pull request #809](https://github.com/Ltilak13/ubiq/pull/809)
- [Pull request #817](https://github.com/Ltilak13/ubiq/pull/817)
- [Pull request #225](https://github.com/Ltilak13/ubiq/pull/225)
- [Pull request #264](https://github.com/Ltilak13/ubiq/pull/264)
- [Pull request #265](https://github.com/Ltilak13/ubiq/pull/265)
- [Pull request #525](https://github.com/Ltilak13/ubiq/pull/525)
- [Pull request #761](https://github.com/Ltilak13/ubiq/pull/761)
- [Pull request #821](https://github.com/Ltilak13/ubiq/pull/821)
- [Pull request #760](https://github.com/Ltilak13/ubiq/pull/760)
- [Pull request #802](https://github.com/Ltilak13/ubiq/pull/802)
- [Pull request #167](https://github.com/Ltilak13/ubiq/pull/167)
- [Pull request #263](https://github.com/Ltilak13/ubiq/pull/263)
- [Pull request #271](https://github.com/Ltilak13/ubiq/pull/271)
- [Pull request #169](https://github.com/Ltilak13/ubiq/pull/169)
- [Pull request #918](https://github.com/Ltilak13/ubiq/pull/918)
- [Pull request #905](https://github.com/Ltilak13/ubiq/pull/905)
- [Pull request #220](https://github.com/Ltilak13/ubiq/pull/220)
- [Pull request #246](https://github.com/Ltilak13/ubiq/pull/246)
- [Pull request #920](https://github.com/Ltilak13/ubiq/pull/920)
- [Pull request #764](https://github.com/Ltilak13/ubiq/pull/764)
- [Pull request #822](https://github.com/Ltilak13/ubiq/pull/822)
- [Pull request #820](https://github.com/Ltilak13/ubiq/pull/820)
- [Pull request #806](https://github.com/Ltilak13/ubiq/pull/806)
- [Pull request #805](https://github.com/Ltilak13/ubiq/pull/805)
- [Pull request #816](https://github.com/Ltilak13/ubiq/pull/816)
<!-- /ubiq:map -->

</details>
