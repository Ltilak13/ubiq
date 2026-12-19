---
name: frontmatter-tracking
status: done
issue: 118
priority: P1
steps:
  feature-records:
    issue: 70
    requires: []
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-issue-70
    base: main
    pr: 116
  goal-issue-hardening:
    requires: []
    scenario: true
    branch: fix-goal-issue-sync-hardening
    base: main
    pr: 114
  sync-github:
    issue: 119
    requires: [feature-records, goal-issue-hardening]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-sync-github
    base: claude/ecstatic-mendel-nkgz6t-issue-70
    pr: 132
  tracking-fields:
    issue: 120
    requires: [sync-github]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-tracking-fields
    base: claude/ecstatic-mendel-nkgz6t-sync-github
    pr: 135
  base-revision-drift-check:
    issue: 171
    requires: [sync-github]
    checks:
      - tests/test_sync.py::test_pull_request_workflow_checks_base_code_and_previews_head_code
    edits:
      - test: tests/test_sync.py::test_pull_request_workflow_checks_base_code_and_previews_head_code
        why: "Decision 0040 moves the module this test reads into `ubiq.tracking`; only the import or path changed."
    review:
      by: Ltilak13
      note: 'The cited test now expects the check to label a difference the base has not applied as pending on the base, where it said already on the base (Refs #489). It still proves this step.'
      at: 4747a76083bd99e0a27e88b68ae8e09ce2be2210
      date: 2026-12-14
    pr: 283
  priority-inheritance:
    issue: 150
    requires: [tracking-fields, plan-records, base-revision-drift-check]
    scenario: true
    pr: 166
  requires-links:
    issue: 121
    requires: [tracking-fields]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-requires-links
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
    pr: 145
  part-of-sub-issues:
    issue: 122
    requires: [tracking-fields]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-part-of
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
    pr: 148
  feature-lifecycle:
    issue: 123
    requires: [tracking-fields]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-feature-lifecycle
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
    pr: 146
  plan-records:
    issue: 124
    requires: [tracking-fields]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-plan-records
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
    pr: 147
  detect-plan-step-cycles:
    issue: 149
    requires: [requires-links, plan-records]
    scenario: true
    pr: 165
  pr-stacks:
    issue: 125
    requires: [requires-links]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-pr-stacks
    base: claude/ecstatic-mendel-nkgz6t-requires-links
    pr: 162
  schema-edge-diagrams:
    scenario: true
    issue: 126
    priority: P2
    requires: [tracking-fields, mermaid-blocks]
    branch: mermaid-typed-priority
    base: main
    pr: 369
  mermaid-blocks:
    issue: 59
    requires: [feature-records]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-issue-59
    base: main
    pr: 117
  workflow-records:
    priority: P2
    requires: [tracking-fields, schema-edge-diagrams]
    checks:
      - tests/test_workflow_records.py::test_a_workflow_without_a_catalog_entry_fails_naming_it
      - tests/test_workflow_records.py::test_an_entry_naming_a_missing_file_fails_at_its_line
      - tests/test_workflow_records.py::test_an_entry_naming_a_missing_feature_fails_at_its_line
      - tests/test_workflow_records.py::test_this_repository_catalogs_and_types_every_workflow_the_action_and_the_hooks
    branch: frontmatter-tracking-finish
    base: main
    pr: 502
    edits:
      - test: tests/test_workflow_records.py::test_this_repository_catalogs_and_types_every_workflow_the_action_and_the_hooks
        why: "now passes the Index alone to measure, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
  backfill:
    issue: 127
    priority: P1
    requires: [feature-lifecycle, plan-records, pr-stacks, part-of-sub-issues, detect-plan-step-cycles, priority-inheritance]
    scenario: true
    branch: claude/loving-planck-3uzfaq-backed-issues
    base: claude/loving-planck-3uzfaq-criteria-backfill
    pr: 196
  step-proof:
    scenario: true
    issue: 234
    priority: P1
    requires: []
    pr: 253
    checks:
      - tests/test_record_scenarios.py::test_a_feature_ships_when_its_scenarios_pass_on_main
      - tests/test_record_scenarios.py::test_one_failing_scenario_keeps_the_issue_open
      - tests/test_record_scenarios.py::test_a_scenario_feature_without_a_scenario_is_e016
      - tests/test_record_scenarios.py::test_a_plan_step_closes_on_its_own_scenarios
      - tests/test_record_scenarios.py::test_a_hand_shipped_feature_needs_a_review
  step-proof-closing:
    issue: 236
    priority: P1
    requires: [step-proof]
    pr: [247, 255]
    checks:
      - tests/test_record_scenarios.py::test_a_proved_step_closes_while_the_plan_stays_active
      - tests/test_record_scenarios.py::test_a_merged_pull_request_alone_is_not_proof
  plan-issue-closing:
    issue: 238
    priority: P3
    requires: [step-proof-closing]
    pr: 258
    checks:
      - tests/test_plan_closes_issue.py::test_a_done_plan_closes_its_issue_with_each_step_and_its_proof
      - tests/test_plan_closes_issue.py::test_a_finished_plan_left_active_is_a_note_and_not_drift
      - tests/test_plan_closes_issue.py::test_a_done_plan_with_an_unproved_step_is_an_error
  proposed-plan-mirroring:
    issue: 237
    priority: P2
    requires: [step-proof-closing]
    checks:
      - tests/test_plan_closes_issue.py::test_a_proposed_plans_step_label_is_checked
      - tests/test_plan_closes_issue.py::test_a_proved_step_of_a_proposed_plan_closes
      - tests/test_plan_closes_issue.py::test_a_proposed_plan_still_creates_nothing
    pr: 259
  unbacked-drift:
    issue: 235
    priority: P2
    requires: []
    advances:
      - goal: work-tracking-goal
        criterion: AC5
    checks:
      - tests/test_open_issue_drift.py::test_a_configured_unbacked_issue_is_drift_naming_the_issue_and_record_kinds
      - tests/test_open_issue_drift.py::test_the_default_only_reports_an_unbacked_issue
      - tests/test_open_issue_drift.py::test_an_ignored_label_exempts_the_issue
      - tests/test_open_issue_drift.py::test_the_settings_are_validated
    pr: 261
  stacked-closing-drift:
    issue: 239
    priority: P2
    requires: []
    pr: 260
    checks:
      - tests/test_pr_evidence.py::test_landed_stacked_pull_request_leaves_its_issue_open
  landed-base-check:
    issue: 240
    priority: P2
    requires: []
    pr: 260
    checks:
      - tests/test_pr_evidence.py::test_merge_into_a_landed_branch_is_stranded_and_open_pull_request_on_it_fails
      - tests/test_pr_evidence.py::test_a_stranded_pull_request_that_a_trunk_pull_request_relands_is_not_reported
  closed-without-proof:
    issue: 241
    priority: P2
    requires: []
    checks:
      - tests/test_record_scenarios.py::test_an_issue_closed_by_hand_while_its_record_is_open_is_closed_unproved
      - tests/test_record_scenarios.py::test_a_done_record_with_a_closed_issue_is_not_closed_unproved
      - tests/test_record_scenarios.py::test_an_open_step_whose_issue_closed_is_closed_unproved_but_the_plan_issue_is_not
      - tests/test_record_scenarios.py::test_a_proved_step_whose_issue_closed_first_gets_its_comment_once
      - tests/test_sync.py::test_an_issue_closed_before_the_sync_gets_its_met_at_comment_once
    edits:
      - test: tests/test_sync.py::test_an_issue_closed_before_the_sync_gets_its_met_at_comment_once
        why: "Decision 0040 moves the module this test reads into `ubiq.tracking`; only the import or path changed."
    pr: 257
  unreachable-criteria:
    issue: 242
    priority: P2
    requires: []
    checks:
      - tests/test_open_issue_drift.py::test_an_unassessed_criterion_with_an_issue_warns_naming_goal_and_label
      - tests/test_open_issue_drift.py::test_a_criterion_with_a_route_to_proof_does_not_warn
      - tests/test_open_issue_drift.py::test_a_tracked_issue_idle_past_the_limit_is_listed_but_not_drift
    pr: 261
  cited-tests:
    requires: [step-proof-closing]
    checks:
      - tests/test_proof.py::test_a_plan_step_closes_on_its_own_cited_tests
      - tests/test_proof_check.py::test_the_results_file_holds_every_test_outcome
      - tests/test_proof_check.py::test_the_runner_runs_the_tests_that_records_cite
    pr: 301
  unrouted-steps:
    priority: P2
    requires: [unreachable-criteria]
    checks:
      - tests/test_unrouted_steps.py::test_a_step_with_an_issue_and_no_proof_warns_naming_the_plan_step_and_issue
      - tests/test_unrouted_steps.py::test_a_step_with_a_route_to_proof_does_not_warn
      - tests/test_unrouted_steps.py::test_a_step_the_sync_opens_an_issue_for_and_no_proof_warns
      - tests/test_unrouted_steps.py::test_a_step_with_no_issue_that_the_sync_does_not_open_does_not_warn
      - tests/test_unrouted_steps.py::test_an_abandoned_or_done_plan_does_not_warn
      - tests/test_unrouted_steps.py::test_a_pull_request_step_with_an_open_marked_issue_is_drift_naming_the_issue
      - tests/test_unrouted_steps.py::test_a_pull_request_step_with_a_closed_or_listed_issue_is_quiet
    pr: 451
  contested-step:
    issue: 488
    priority: P2
    requires: [pr-stacks]
    checks:
      - tests/test_contested_step.py::test_two_open_pull_requests_on_one_step_warn_naming_both
      - tests/test_contested_step.py::test_each_way_of_working_on_a_step_counts_and_one_pull_request_alone_is_quiet
      - tests/test_contested_step.py::test_pull_requests_the_step_lists_in_its_pr_are_not_contested
      - tests/test_contested_step.py::test_edited_steps_maps_changed_frontmatter_lines_to_their_step
      - tests/test_contested_step.py::test_github_pulls_read_body_refs_markers_and_plan_step_edits
    branch: frontmatter-tracking-finish
    base: main
    pr: 502
  rate-limit-errors:
    priority: P2
    requires: [sync-github]
    checks:
      - tests/test_rate_limit.py::test_a_rate_limit_403_names_the_quota_and_the_reset_time
      - tests/test_rate_limit.py::test_a_reset_time_out_of_range_or_unreadable_is_an_unknown_time
      - tests/test_rate_limit.py::test_a_secondary_rate_limit_names_the_wait
      - tests/test_rate_limit.py::test_other_refusals_are_unchanged
    pr: 452
  ready-work-report:
    issue: 462
    priority: P2
    requires: [plan-records, pr-stacks]
    checks:
      - tests/test_ready_work.py::test_ready_steps_are_open_steps_whose_requires_are_all_proved
      - tests/test_ready_work.py::test_an_open_pull_request_covers_a_step_through_its_pr_or_its_branch
      - tests/test_ready_work.py::test_without_github_the_coverage_comes_from_each_steps_pr
      - tests/test_ready_work.py::test_a_proposed_plan_lists_its_steps_that_have_no_issue
      - tests/test_ready_work.py::test_a_step_with_executable_proof_is_undecided_until_results_decide_it
      - tests/test_ready_work.py::test_the_report_never_fails
      - tests/test_ready_work.py::test_with_the_pull_requests_read_a_ready_step_is_ready
    branch: frontmatter-tracking-finish
    base: main
    pr: 502
  environment-doctor:
    issue: 463
    priority: P2
    requires: []
    checks:
      - tests/test_doctor.py::test_the_doctor_script_passes_when_ubiq_imports_from_the_checkout
      - tests/test_doctor.py::test_the_doctor_script_fails_and_names_both_paths_when_another_ubiq_shadows_the_checkout
      - tests/test_doctor.py::test_the_doctor_script_outside_a_ubiq_checkout_says_so_without_failing
    branch: frontmatter-tracking-finish
    base: main
    pr: 502
  sync-check-pending:
    issue: 489
    priority: P2
    requires: []
    checks:
      - tests/test_sync.py::test_check_baseline_labels_differences_that_a_sync_fixes_as_pending
      - tests/test_plan_records.py::test_a_required_step_without_an_issue_fails_the_check_only_when_no_run_creates_one
    advances:
      - goal: work-tracking-goal
        criterion: AC6
    branch: frontmatter-tracking-finish
    base: main
    pr: 502
  cited-checks-fail-on-base:
    issue: 490
    priority: P2
    requires: []
    checks:
      - tests/test_cited_checks_fail_on_base.py::test_newly_cited_ids_compare_each_record_at_base_and_head
      - tests/test_cited_checks_fail_on_base.py::test_a_newly_cited_test_that_passes_at_the_base_fails
      - tests/test_cited_checks_fail_on_base.py::test_main_runs_the_cited_tests_at_the_base_with_pytest
    advances:
      - goal: work-tracking-goal
        criterion: AC7
    branch: frontmatter-tracking-finish
    base: main
    pr: 502
  cited-test-edit-guard:
    issue: 491
    priority: P2
    requires: []
    checks:
      - tests/test_cited_test_edits.py::test_editing_a_cited_test_fails
      - tests/test_cited_test_edits.py::test_deleting_a_cited_test_or_its_file_fails
      - tests/test_cited_test_edits.py::test_other_tests_in_the_same_file_may_change
      - tests/test_cited_test_edits.py::test_changing_the_citing_record_too_passes
      - tests/test_cited_test_edits.py::test_changing_another_record_in_the_same_file_does_not_pass
    advances:
      - goal: work-tracking-goal
        criterion: AC7
    branch: frontmatter-tracking-finish
    base: main
    pr: 502
  pinned-markdownlint:
    issue: 492
    priority: P2
    requires: []
    checks:
      - tests/test_markdownlint_config.py::test_the_hook_lints_changed_markdown_through_the_pinned_pre_commit_hook_and_blocks_on_a_finding
      - tests/test_markdownlint_config.py::test_the_hook_says_how_to_set_up_when_pre_commit_is_not_installed_and_lets_the_edit_stand
      - tests/test_markdownlint_config.py::test_the_hook_lets_the_edit_stand_when_pre_commit_itself_fails
    advances:
      - goal: human-agent-readability-goal
        criterion: AC8
    branch: frontmatter-tracking-finish
    base: main
    pr: 502
  workflow-records-rest:
    issue: 133
    priority: P2
    requires: [workflow-records]
    scenario: true
    branch: claude/brave-fermi-w3v31i-fmt-scenarios
    base: claude/brave-fermi-w3v31i-fmt-diagram
    pr: [786, 787, 788, 789]
  landed-step-prs:
    priority: P1
    requires: [ready-work-report, contested-step]
    branch: claude/charming-dirac-fc0no5
    base: main
    pr: 530
    checks:
      - tests/test_landed_steps.py::test_w019_reports_a_proved_step_and_one_whose_issue_closed_that_name_no_pr
      - tests/test_landed_steps.py::test_record_prs_writes_the_merged_pull_request_that_closed_the_steps_issue
      - tests/test_landed_steps.py::test_record_prs_falls_back_to_the_pull_request_that_cited_the_steps_tests
      - tests/test_landed_steps.py::test_record_prs_names_the_stack_layer_that_wrote_the_steps_lines
      - tests/test_landed_steps.py::test_record_prs_also_writes_the_issue_the_sync_opened_for_the_step
      - tests/test_landed_steps.py::test_an_open_pull_request_on_a_landed_step_whose_merged_pull_request_is_unlisted_is_drift
      - tests/test_landed_steps.py::test_next_lists_a_step_whose_work_merged_as_landed_not_ready
  next-unverified:
    priority: P1
    requires: [landed-step-prs]
    branch: claude/next-unverified
    base: main
    pr: 763
    checks:
      - tests/test_ready_work.py::test_without_github_every_ready_step_is_unverified_in_text_and_json
      - tests/test_ready_work.py::test_a_failed_pull_request_read_leaves_the_steps_unverified
      - tests/test_ready_work.py::test_with_the_pull_requests_read_a_ready_step_is_ready
---

# Plan: frontmatter tracking

This plan sequences the work in the frontmatter tracking spec (#118). Its
frontmatter is the source for the order, branches, and pull requests of each
step. GitHub's sub-issues and blocked-by links on the spec mirror it.

## How to read the steps

- `requires` names the steps that must finish first. A step's pull request is
  stacked on the branch of the step it requires, recorded as `base`.
- `pr` is the pull request that implements the step, once it is open.
- A step whose requirements live on different branches (`sync-github`) is based
  on one and merges the other in. Its pull request shows the merged commits
  until that branch reaches `main`.
- An open pull request puts the step in review. The tests it cites in `checks:`
  or its tagged scenarios prove it done when they pass on `main`. A recorded review
  stands in only where no test can, and says why in `untestable`.
- `cited-tests` lets every record cite the tests that prove it, so a review no longer
  closes work that a test can check ([cited tests](../../github-sync.md#cited-tests)).
- `unrouted-steps` warns about a step whose issue no proof can close: `ubiq check` reports
  [W017](../../spec.md#diagnostics), and the sync warns about a step with a `pr` and no `issue`
  while an open issue carries its marker. `UNROUTED_STEPS` in
  [test_unrouted_steps.py](../../../tests/test_unrouted_steps.py) lists the steps of this repository
  that W017 reports today, so a new one fails the tests until it is added there on purpose.
- `contested-step` makes `ubiq sync github` warn when two or more open pull requests
  work on the same plan step: each references the step's issue (`Refs`, a closing keyword, or
  the step's marker), or each edits that step in its plan's frontmatter. The warning names the
  plan, the step, and every pull request, and it is never drift. Pull requests #458 and #461
  both designed one step with rival decision records, and neither author saw the other.
  [Detect collisions between open pull requests](https://github.com/Ltilak13/ubiq/issues/159)
  compares features and symbols, so it does not report a shared step. The step's PR adds
  `tests/test_contested_step.py::test_two_open_pull_requests_on_one_step_warn_naming_both` and
  cites it in `checks:`.
- `rate-limit-errors` names a GitHub rate-limit refusal with the quota left and its reset
  time, so a failed sync check says why it could not read the issues.
- `ready-work-report` adds `ubiq next`, a deterministic report of the work that can start.
  For each plan it lists the open steps whose `requires` are all done, marks a step that an
  open pull request already covers (the step's `pr`, or an open pull request whose head is
  the step's `branch`), and lists the steps of proposed plans that have no issue. It is a
  report and never fails. `ubiq query` ([query](../../query.md)) cannot express it: it selects
  records from configured `x-ubiq.collections` by exact field values and follows one declared
  relationship, so it neither reads plan steps nor works out which prerequisites are done,
  and it reads no pull requests. `ubiq plan --next` is a different report: the features a
  repository has not adopted.
- `next-unverified` makes the output of `ubiq next` carry the rule that a step is not free
  until the open and merged pull requests were searched. When they were not read (no token or
  repository, or the read failed), each ready step has `status: unverified` in the JSON and
  reads `unverified, not known free` in the text, and the command still exits 0, because the
  report names its own gap and exit 2 is for a run that could not report.
- `environment-doctor` adds `ubiq doctor`, which fails when the running `ubiq` is imported
  from somewhere other than the checkout's `src/`, for example a non-editable install that
  shadows the editable one. `scripts/dev-env.sh` (#442) calls
  `ubiq doctor` after it sets up a worktree's virtual environment, so the import check lives
  once. Outside a ubiq checkout it reports that there is nothing to compare and passes.
  Step `doctor-to-script` of plan [fewer-commands](fewer-commands.md) later moved the
  check to [doctor.py](../../../scripts/doctor.py), and its tests now cite the script.
- `unbacked-drift` (#235) advances work-tracking AC5: each open issue is named by a record,
  or the dry run lists it as unbacked. Every open issue then had a record. The plan steps
  for #221 (`map-link-targets` of [no-code-dogfood](../no-code-dogfood.md)), #224 (`diagram-accessibility`
  of [no-code-spec-views](../no-code-spec-views.md)), and #234 to #242 (this plan) were added to give
  each one, and the blocked-by links that someone added by hand on #59, #65, and #67 are
  `requires` entries. The criterion stays `partial` until `--check` passes on `main` and a
  reviewer judges it.
- `sync-check-pending` closes the two gaps that work-tracking AC6 names. The pull
  request sync check labels a difference that the apply run on `main` has not reached
  as pending, not as `already on the base` or `fixed by this change`. And a `warn` that
  `--apply` cannot fix, such as a `requires` that names a step with no issue yet (#374),
  no longer fails the check. In detail, on 2026-12-11 the check labels a difference that
  `--apply` fixes as `pending on the base` while the apply run on `main` has not reached it,
  as `pending on merge` when the pull request adds it, and as `no longer pending` when
  the apply run finishes between the check's two reads. `already on the base` and
  `fixed by this change` name only differences that `--apply` cannot fix. A plan step's
  `requires` that names a step with no issue yet is a pending `warn` that does not fail
  the check when a sync run will create that issue, and it still fails when no run will.
- `cited-checks-fail-on-base` and `cited-test-edit-guard` advance work-tracking AC7. A
  record closes on the tests it cites, and that proof holds only if the tests failed
  before the work and still state the criterion after it.
- `cited-checks-fail-on-base`: a test that a pull request newly cites in a record's
  `checks:` proves nothing if it already passed before the change. A CI script finds each
  node id the pull request adds to a `checks:` list, runs it at the merge base, and fails
  when that test exists there and passes. A cited test that does not exist at the merge
  base is new and passes this check.
- `cited-test-edit-guard`: a cited test is the proof of the record that cites it, so
  weakening or deleting it can close that record without the work. CI fails when a pull
  request edits or deletes a test that a record cites in `checks:`, unless the same pull
  request also changes that record, which puts the edit in front of its reviewer.
- `pinned-markdownlint` advances human and agent usability AC8, markdownlint in CI and in
  the agent edit hooks. Pull request #442 lints Markdown for agents and CI through a
  pinned hook in [.pre-commit-config.yaml](../../../.pre-commit-config.yaml), so parallel runs
  don't each fetch markdownlint from the npm registry and hang. The
  [edit hook](../../../.codex/hooks/markdownlint.sh) still runs whatever `markdownlint-cli2` is
  on `PATH`, unpinned, and skips linting when none is. This step moves the edit hook onto the
  command that pre-commit hook pins. As of 2026-12-11 the edit hooks run it through the
  worktree's `.venv/bin/pre-commit`, so agents and CI lint with one version.
- `view-sync` (#134) moved to its own plan, [view sync](../view-sync.md), on 2026-12-11.
- `workflow-records-rest` (#133) finishes what `workflow-records` left out: a pinned,
  vendored GitHub workflow schema in place of the hand-written `github-config.yaml`, the
  checked diagram of features, workflows, and records, the `reads` field (records a workflow
  reads, across namespaces), and the `@workflow-records-rest` scenarios.

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. The links below the
diagram open the tracked steps and prerequisite plans. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=90c36ed437d9 -->
```mermaid
flowchart LR
  accTitle: Which frontmatter-tracking steps wait on which?
  accDescr {
    frontmatter-tracking has 38 steps.
    No prerequisites: cited-checks-fail-on-base, cited-test-edit-guard, closed-without-proof, environment-doctor, feature-records, goal-issue-hardening, landed-base-check, pinned-markdownlint, stacked-closing-drift, step-proof, sync-check-pending, unbacked-drift and unreachable-criteria.
    backfill waits on detect-plan-step-cycles, feature-lifecycle, part-of-sub-issues, plan-records, pr-stacks and priority-inheritance.
    base-revision-drift-check waits on sync-github.
    cited-tests waits on step-proof-closing.
    contested-step waits on pr-stacks.
    detect-plan-step-cycles waits on plan-records and requires-links.
    feature-lifecycle waits on tracking-fields.
    landed-step-prs waits on contested-step and ready-work-report.
    mermaid-blocks waits on feature-records.
    next-unverified waits on landed-step-prs.
    part-of-sub-issues waits on tracking-fields.
    plan-issue-closing waits on step-proof-closing.
    plan-records waits on tracking-fields.
    pr-stacks waits on requires-links.
    priority-inheritance waits on base-revision-drift-check, plan-records and tracking-fields.
    proposed-plan-mirroring waits on step-proof-closing.
    rate-limit-errors waits on sync-github.
    ready-work-report waits on plan-records and pr-stacks.
    requires-links waits on tracking-fields.
    schema-edge-diagrams waits on mermaid-blocks and tracking-fields.
    step-proof-closing waits on step-proof.
    sync-github waits on feature-records and goal-issue-hardening.
    tracking-fields waits on sync-github.
    unrouted-steps waits on unreachable-criteria.
    workflow-records waits on schema-edge-diagrams and tracking-fields.
    workflow-records-rest waits on workflow-records.
    Nothing waits on backfill, cited-checks-fail-on-base, cited-test-edit-guard, cited-tests, closed-without-proof, environment-doctor, landed-base-check, next-unverified, pinned-markdownlint, plan-issue-closing, proposed-plan-mirroring, rate-limit-errors, stacked-closing-drift, sync-check-pending, unbacked-drift, unrouted-steps and workflow-records-rest.
    Implemented by pull requests: backfill (#196), base-revision-drift-check (#283), cited-checks-fail-on-base (#502), cited-test-edit-guard (#502), cited-tests (#301), closed-without-proof (#257), contested-step (#502), detect-plan-step-cycles (#165), environment-doctor (#502), feature-lifecycle (#146), feature-records (#116), goal-issue-hardening (#114), landed-base-check (#260), landed-step-prs (#530), mermaid-blocks (#117), next-unverified (#763), part-of-sub-issues (#148), pinned-markdownlint (#502), plan-issue-closing (#258), plan-records (#147), pr-stacks (#162), priority-inheritance (#166), proposed-plan-mirroring (#259), rate-limit-errors (#452), ready-work-report (#502), requires-links (#145), schema-edge-diagrams (#369), stacked-closing-drift (#260), step-proof (#253), step-proof-closing (#247), step-proof-closing (#255), sync-check-pending (#502), sync-github (#132), tracking-fields (#135), unbacked-drift (#261), unreachable-criteria (#261), unrouted-steps (#451), workflow-records (#502), workflow-records-rest (#786), workflow-records-rest (#787), workflow-records-rest (#788) and workflow-records-rest (#789).
  }
  step_1["backfill (#35;127)"]
  step_2["base-revision-drift-check (#35;171)"]
  step_3["cited-checks-fail-on-base (#35;490)"]
  step_4["cited-test-edit-guard (#35;491)"]
  step_5["cited-tests"]
  step_6["closed-without-proof (#35;241)"]
  step_7["contested-step (#35;488)"]
  step_8["detect-plan-step-cycles (#35;149)"]
  step_9["environment-doctor (#35;463)"]
  step_10["feature-lifecycle (#35;123)"]
  step_11["feature-records (#35;70)"]
  step_12["goal-issue-hardening"]
  step_13["landed-base-check (#35;240)"]
  step_14["landed-step-prs"]
  step_15["mermaid-blocks (#35;59)"]
  step_16["next-unverified"]
  step_17["part-of-sub-issues (#35;122)"]
  step_18["pinned-markdownlint (#35;492)"]
  step_19["plan-issue-closing (#35;238)"]
  step_20["plan-records (#35;124)"]
  step_21["pr-stacks (#35;125)"]
  step_22["priority-inheritance (#35;150)"]
  step_23["proposed-plan-mirroring (#35;237)"]
  step_24["rate-limit-errors"]
  step_25["ready-work-report (#35;462)"]
  step_26["requires-links (#35;121)"]
  step_27["schema-edge-diagrams (#35;126)"]
  step_28["stacked-closing-drift (#35;239)"]
  step_29["step-proof (#35;234)"]
  step_30["step-proof-closing (#35;236)"]
  step_31["sync-check-pending (#35;489)"]
  step_32["sync-github (#35;119)"]
  step_33["tracking-fields (#35;120)"]
  step_34["unbacked-drift (#35;235)"]
  step_35["unreachable-criteria (#35;242)"]
  step_36["unrouted-steps"]
  step_37["workflow-records"]
  step_38["workflow-records-rest (#35;133)"]
  pr_196["Pull request #35;196"]
  pr_283["Pull request #35;283"]
  pr_502["Pull request #35;502"]
  pr_301["Pull request #35;301"]
  pr_257["Pull request #35;257"]
  pr_165["Pull request #35;165"]
  pr_146["Pull request #35;146"]
  pr_116["Pull request #35;116"]
  pr_114["Pull request #35;114"]
  pr_260["Pull request #35;260"]
  pr_530["Pull request #35;530"]
  pr_117["Pull request #35;117"]
  pr_763["Pull request #35;763"]
  pr_148["Pull request #35;148"]
  pr_258["Pull request #35;258"]
  pr_147["Pull request #35;147"]
  pr_162["Pull request #35;162"]
  pr_166["Pull request #35;166"]
  pr_259["Pull request #35;259"]
  pr_452["Pull request #35;452"]
  pr_145["Pull request #35;145"]
  pr_369["Pull request #35;369"]
  pr_253["Pull request #35;253"]
  pr_247["Pull request #35;247"]
  pr_255["Pull request #35;255"]
  pr_132["Pull request #35;132"]
  pr_135["Pull request #35;135"]
  pr_261["Pull request #35;261"]
  pr_451["Pull request #35;451"]
  pr_786["Pull request #35;786"]
  pr_787["Pull request #35;787"]
  pr_788["Pull request #35;788"]
  pr_789["Pull request #35;789"]
  step_8 --> step_1
  step_10 --> step_1
  step_17 --> step_1
  step_20 --> step_1
  step_21 --> step_1
  step_22 --> step_1
  step_32 --> step_2
  step_30 --> step_5
  step_21 --> step_7
  step_20 --> step_8
  step_26 --> step_8
  step_33 --> step_10
  step_7 --> step_14
  step_25 --> step_14
  step_11 --> step_15
  step_14 --> step_16
  step_33 --> step_17
  step_30 --> step_19
  step_33 --> step_20
  step_26 --> step_21
  step_2 --> step_22
  step_20 --> step_22
  step_33 --> step_22
  step_30 --> step_23
  step_32 --> step_24
  step_20 --> step_25
  step_21 --> step_25
  step_33 --> step_26
  step_15 --> step_27
  step_33 --> step_27
  step_29 --> step_30
  step_11 --> step_32
  step_12 --> step_32
  step_32 --> step_33
  step_35 --> step_36
  step_27 --> step_37
  step_33 --> step_37
  step_37 --> step_38
  step_1 -->|implemented by| pr_196
  step_2 -->|implemented by| pr_283
  step_3 -->|implemented by| pr_502
  step_4 -->|implemented by| pr_502
  step_5 -->|implemented by| pr_301
  step_6 -->|implemented by| pr_257
  step_7 -->|implemented by| pr_502
  step_8 -->|implemented by| pr_165
  step_9 -->|implemented by| pr_502
  step_10 -->|implemented by| pr_146
  step_11 -->|implemented by| pr_116
  step_12 -->|implemented by| pr_114
  step_13 -->|implemented by| pr_260
  step_14 -->|implemented by| pr_530
  step_15 -->|implemented by| pr_117
  step_16 -->|implemented by| pr_763
  step_17 -->|implemented by| pr_148
  step_18 -->|implemented by| pr_502
  step_19 -->|implemented by| pr_258
  step_20 -->|implemented by| pr_147
  step_21 -->|implemented by| pr_162
  step_22 -->|implemented by| pr_166
  step_23 -->|implemented by| pr_259
  step_24 -->|implemented by| pr_452
  step_25 -->|implemented by| pr_502
  step_26 -->|implemented by| pr_145
  step_27 -->|implemented by| pr_369
  step_28 -->|implemented by| pr_260
  step_29 -->|implemented by| pr_253
  step_30 -->|implemented by| pr_247
  step_30 -->|implemented by| pr_255
  step_31 -->|implemented by| pr_502
  step_32 -->|implemented by| pr_132
  step_33 -->|implemented by| pr_135
  step_34 -->|implemented by| pr_261
  step_35 -->|implemented by| pr_261
  step_36 -->|implemented by| pr_451
  step_37 -->|implemented by| pr_502
  step_38 -->|implemented by| pr_786
  step_38 -->|implemented by| pr_787
  step_38 -->|implemented by| pr_788
  step_38 -->|implemented by| pr_789
  click step_1 "https://github.com/Ltilak13/ubiq/issues/127"
  click step_2 "https://github.com/Ltilak13/ubiq/issues/171"
  click step_3 "https://github.com/Ltilak13/ubiq/issues/490"
  click step_4 "https://github.com/Ltilak13/ubiq/issues/491"
  click step_6 "https://github.com/Ltilak13/ubiq/issues/241"
  click step_7 "https://github.com/Ltilak13/ubiq/issues/488"
  click step_8 "https://github.com/Ltilak13/ubiq/issues/149"
  click step_9 "https://github.com/Ltilak13/ubiq/issues/463"
  click step_10 "https://github.com/Ltilak13/ubiq/issues/123"
  click step_11 "https://github.com/Ltilak13/ubiq/issues/70"
  click step_13 "https://github.com/Ltilak13/ubiq/issues/240"
  click step_15 "https://github.com/Ltilak13/ubiq/issues/59"
  click step_17 "https://github.com/Ltilak13/ubiq/issues/122"
  click step_18 "https://github.com/Ltilak13/ubiq/issues/492"
  click step_19 "https://github.com/Ltilak13/ubiq/issues/238"
  click step_20 "https://github.com/Ltilak13/ubiq/issues/124"
  click step_21 "https://github.com/Ltilak13/ubiq/issues/125"
  click step_22 "https://github.com/Ltilak13/ubiq/issues/150"
  click step_23 "https://github.com/Ltilak13/ubiq/issues/237"
  click step_25 "https://github.com/Ltilak13/ubiq/issues/462"
  click step_26 "https://github.com/Ltilak13/ubiq/issues/121"
  click step_27 "https://github.com/Ltilak13/ubiq/issues/126"
  click step_28 "https://github.com/Ltilak13/ubiq/issues/239"
  click step_29 "https://github.com/Ltilak13/ubiq/issues/234"
  click step_30 "https://github.com/Ltilak13/ubiq/issues/236"
  click step_31 "https://github.com/Ltilak13/ubiq/issues/489"
  click step_32 "https://github.com/Ltilak13/ubiq/issues/119"
  click step_33 "https://github.com/Ltilak13/ubiq/issues/120"
  click step_34 "https://github.com/Ltilak13/ubiq/issues/235"
  click step_35 "https://github.com/Ltilak13/ubiq/issues/242"
  click step_38 "https://github.com/Ltilak13/ubiq/issues/133"
  click pr_196 "https://github.com/Ltilak13/ubiq/pull/196"
  click pr_283 "https://github.com/Ltilak13/ubiq/pull/283"
  click pr_502 "https://github.com/Ltilak13/ubiq/pull/502"
  click pr_301 "https://github.com/Ltilak13/ubiq/pull/301"
  click pr_257 "https://github.com/Ltilak13/ubiq/pull/257"
  click pr_165 "https://github.com/Ltilak13/ubiq/pull/165"
  click pr_146 "https://github.com/Ltilak13/ubiq/pull/146"
  click pr_116 "https://github.com/Ltilak13/ubiq/pull/116"
  click pr_114 "https://github.com/Ltilak13/ubiq/pull/114"
  click pr_260 "https://github.com/Ltilak13/ubiq/pull/260"
  click pr_530 "https://github.com/Ltilak13/ubiq/pull/530"
  click pr_117 "https://github.com/Ltilak13/ubiq/pull/117"
  click pr_763 "https://github.com/Ltilak13/ubiq/pull/763"
  click pr_148 "https://github.com/Ltilak13/ubiq/pull/148"
  click pr_258 "https://github.com/Ltilak13/ubiq/pull/258"
  click pr_147 "https://github.com/Ltilak13/ubiq/pull/147"
  click pr_162 "https://github.com/Ltilak13/ubiq/pull/162"
  click pr_166 "https://github.com/Ltilak13/ubiq/pull/166"
  click pr_259 "https://github.com/Ltilak13/ubiq/pull/259"
  click pr_452 "https://github.com/Ltilak13/ubiq/pull/452"
  click pr_145 "https://github.com/Ltilak13/ubiq/pull/145"
  click pr_369 "https://github.com/Ltilak13/ubiq/pull/369"
  click pr_253 "https://github.com/Ltilak13/ubiq/pull/253"
  click pr_247 "https://github.com/Ltilak13/ubiq/pull/247"
  click pr_255 "https://github.com/Ltilak13/ubiq/pull/255"
  click pr_132 "https://github.com/Ltilak13/ubiq/pull/132"
  click pr_135 "https://github.com/Ltilak13/ubiq/pull/135"
  click pr_261 "https://github.com/Ltilak13/ubiq/pull/261"
  click pr_451 "https://github.com/Ltilak13/ubiq/pull/451"
  click pr_786 "https://github.com/Ltilak13/ubiq/pull/786"
  click pr_787 "https://github.com/Ltilak13/ubiq/pull/787"
  click pr_788 "https://github.com/Ltilak13/ubiq/pull/788"
  click pr_789 "https://github.com/Ltilak13/ubiq/pull/789"
```

**Open the records**

- [backfill (#127)](https://github.com/Ltilak13/ubiq/issues/127)
- [base-revision-drift-check (#171)](https://github.com/Ltilak13/ubiq/issues/171)
- [cited-checks-fail-on-base (#490)](https://github.com/Ltilak13/ubiq/issues/490)
- [cited-test-edit-guard (#491)](https://github.com/Ltilak13/ubiq/issues/491)
- [closed-without-proof (#241)](https://github.com/Ltilak13/ubiq/issues/241)
- [contested-step (#488)](https://github.com/Ltilak13/ubiq/issues/488)
- [detect-plan-step-cycles (#149)](https://github.com/Ltilak13/ubiq/issues/149)
- [environment-doctor (#463)](https://github.com/Ltilak13/ubiq/issues/463)
- [feature-lifecycle (#123)](https://github.com/Ltilak13/ubiq/issues/123)
- [feature-records (#70)](https://github.com/Ltilak13/ubiq/issues/70)
- [landed-base-check (#240)](https://github.com/Ltilak13/ubiq/issues/240)
- [mermaid-blocks (#59)](https://github.com/Ltilak13/ubiq/issues/59)
- [part-of-sub-issues (#122)](https://github.com/Ltilak13/ubiq/issues/122)
- [pinned-markdownlint (#492)](https://github.com/Ltilak13/ubiq/issues/492)
- [plan-issue-closing (#238)](https://github.com/Ltilak13/ubiq/issues/238)
- [plan-records (#124)](https://github.com/Ltilak13/ubiq/issues/124)
- [pr-stacks (#125)](https://github.com/Ltilak13/ubiq/issues/125)
- [priority-inheritance (#150)](https://github.com/Ltilak13/ubiq/issues/150)
- [proposed-plan-mirroring (#237)](https://github.com/Ltilak13/ubiq/issues/237)
- [ready-work-report (#462)](https://github.com/Ltilak13/ubiq/issues/462)
- [requires-links (#121)](https://github.com/Ltilak13/ubiq/issues/121)
- [schema-edge-diagrams (#126)](https://github.com/Ltilak13/ubiq/issues/126)
- [stacked-closing-drift (#239)](https://github.com/Ltilak13/ubiq/issues/239)
- [step-proof (#234)](https://github.com/Ltilak13/ubiq/issues/234)
- [step-proof-closing (#236)](https://github.com/Ltilak13/ubiq/issues/236)
- [sync-check-pending (#489)](https://github.com/Ltilak13/ubiq/issues/489)
- [sync-github (#119)](https://github.com/Ltilak13/ubiq/issues/119)
- [tracking-fields (#120)](https://github.com/Ltilak13/ubiq/issues/120)
- [unbacked-drift (#235)](https://github.com/Ltilak13/ubiq/issues/235)
- [unreachable-criteria (#242)](https://github.com/Ltilak13/ubiq/issues/242)
- [workflow-records-rest (#133)](https://github.com/Ltilak13/ubiq/issues/133)
- [Pull request #196](https://github.com/Ltilak13/ubiq/pull/196)
- [Pull request #283](https://github.com/Ltilak13/ubiq/pull/283)
- [Pull request #502](https://github.com/Ltilak13/ubiq/pull/502)
- [Pull request #301](https://github.com/Ltilak13/ubiq/pull/301)
- [Pull request #257](https://github.com/Ltilak13/ubiq/pull/257)
- [Pull request #165](https://github.com/Ltilak13/ubiq/pull/165)
- [Pull request #146](https://github.com/Ltilak13/ubiq/pull/146)
- [Pull request #116](https://github.com/Ltilak13/ubiq/pull/116)
- [Pull request #114](https://github.com/Ltilak13/ubiq/pull/114)
- [Pull request #260](https://github.com/Ltilak13/ubiq/pull/260)
- [Pull request #530](https://github.com/Ltilak13/ubiq/pull/530)
- [Pull request #117](https://github.com/Ltilak13/ubiq/pull/117)
- [Pull request #763](https://github.com/Ltilak13/ubiq/pull/763)
- [Pull request #148](https://github.com/Ltilak13/ubiq/pull/148)
- [Pull request #258](https://github.com/Ltilak13/ubiq/pull/258)
- [Pull request #147](https://github.com/Ltilak13/ubiq/pull/147)
- [Pull request #162](https://github.com/Ltilak13/ubiq/pull/162)
- [Pull request #166](https://github.com/Ltilak13/ubiq/pull/166)
- [Pull request #259](https://github.com/Ltilak13/ubiq/pull/259)
- [Pull request #452](https://github.com/Ltilak13/ubiq/pull/452)
- [Pull request #145](https://github.com/Ltilak13/ubiq/pull/145)
- [Pull request #369](https://github.com/Ltilak13/ubiq/pull/369)
- [Pull request #253](https://github.com/Ltilak13/ubiq/pull/253)
- [Pull request #247](https://github.com/Ltilak13/ubiq/pull/247)
- [Pull request #255](https://github.com/Ltilak13/ubiq/pull/255)
- [Pull request #132](https://github.com/Ltilak13/ubiq/pull/132)
- [Pull request #135](https://github.com/Ltilak13/ubiq/pull/135)
- [Pull request #261](https://github.com/Ltilak13/ubiq/pull/261)
- [Pull request #451](https://github.com/Ltilak13/ubiq/pull/451)
- [Pull request #786](https://github.com/Ltilak13/ubiq/pull/786)
- [Pull request #787](https://github.com/Ltilak13/ubiq/pull/787)
- [Pull request #788](https://github.com/Ltilak13/ubiq/pull/788)
- [Pull request #789](https://github.com/Ltilak13/ubiq/pull/789)
<!-- /ubiq:map -->

</details>

## Which features does step PR drift require?

<!-- ubiq:graph target=feature:step-pr-drift kind=requires depth=1 -->

```mermaid
flowchart LR
  accTitle: Dependencies of feature:step pr drift
  accDescr: 3 records joined by 2 requires edges. Priorities: feature:step pr drift (P2).
  github_sync["feature:github sync"]
  plan_records["feature:plan records"]
  step_pr_drift["feature:step pr drift"]
  step_pr_drift --> github_sync
  step_pr_drift --> plan_records
  classDef priorityP2 stroke-width:2px
  class step_pr_drift priorityP2
```

<!-- /ubiq:graph -->

## Status of this record

[The plan schema](../../../.ubiq/schemas/plan.yaml) validates this record, and
`ubiq sync github` mirrors its steps. The `pr` of a step is still written by
hand: record it in the pull request that opens it, and check merged steps
against GitHub when the plan changes (#184 tracks deriving it).
