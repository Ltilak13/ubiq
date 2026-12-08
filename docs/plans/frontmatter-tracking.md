---
name: frontmatter-tracking
status: active
issue: 118
priority: P1
trunk: main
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
    issue: 133
    priority: P2
    requires: [tracking-fields, schema-edge-diagrams]
    branch: claude/ecstatic-mendel-nkgz6t-workflow-records
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
  view-sync:
    issue: 134
    priority: P3
    requires: [tracking-fields, schema-edge-diagrams]
    branch: claude/ecstatic-mendel-nkgz6t-view-sync
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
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
  unbacked-drift:
    issue: 235
    priority: P2
    requires: []
    checks:
      - tests/test_open_issue_drift.py::test_a_configured_unbacked_issue_is_drift_naming_the_issue_and_record_kinds
      - tests/test_open_issue_drift.py::test_the_default_only_reports_an_unbacked_issue
      - tests/test_open_issue_drift.py::test_an_ignored_label_exempts_the_issue
      - tests/test_open_issue_drift.py::test_the_settings_are_validated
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
  unreachable-criteria:
    issue: 242
    priority: P2
    requires: []
    checks:
      - tests/test_open_issue_drift.py::test_an_unassessed_criterion_with_an_issue_warns_naming_goal_and_label
      - tests/test_open_issue_drift.py::test_a_criterion_with_a_route_to_proof_does_not_warn
      - tests/test_open_issue_drift.py::test_a_tracked_issue_idle_past_the_limit_is_listed_but_not_drift
  cited-tests:
    requires: [step-proof-closing]
    checks:
      - tests/test_proof.py::test_a_plan_step_closes_on_its_own_cited_tests
      - tests/test_proof_check.py::test_the_results_file_holds_every_test_outcome
      - tests/test_proof_check.py::test_the_runner_runs_the_tests_that_records_cite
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
  rate-limit-errors:
    priority: P2
    requires: [sync-github]
    checks:
      - tests/test_rate_limit.py::test_a_rate_limit_403_names_the_quota_and_the_reset_time
      - tests/test_rate_limit.py::test_a_reset_time_out_of_range_or_unreadable_is_an_unknown_time
      - tests/test_rate_limit.py::test_a_secondary_rate_limit_names_the_wait
      - tests/test_rate_limit.py::test_other_refusals_are_unchanged
  ready-work-report:
    priority: P2
    requires: [plan-records, pr-stacks]
  environment-doctor:
    priority: P2
    requires: []
  graph-click-targets:
    priority: P2
    requires: [mermaid-blocks]
    checks:
      - tests/test_mermaid.py::test_a_configured_repository_gives_each_record_a_click_to_its_file
      - tests/test_mermaid.py::test_a_record_of_another_repository_or_outside_the_root_has_no_click
      - tests/test_dogfood_diagrams.py::test_pilot_map_clicks_are_absolute_and_open_files_of_this_repository
  overlap-variants:
    priority: P2
    requires: []
    checks:
      - tests/test_graph.py::test_overlap_reports_the_wordings_of_a_passage_whose_copies_drifted
      - tests/test_graph.py::test_copies_that_differ_by_a_name_are_one_wording
      - tests/test_graph.py::test_two_records_that_resemble_each_other_are_a_cluster_not_drift
      - tests/test_graph.py::test_overlap_text_output_lists_each_wording_with_its_locations
  graph-block-write:
    priority: P2
    requires: [graph-click-targets]
    checks:
      - tests/test_mermaid.py::test_write_rewrites_a_stale_block_and_leaves_a_current_one_alone
      - tests/test_mermaid.py::test_write_leaves_a_block_it_cannot_draw_and_takes_no_selection
  regenerate-blocks-after-web-edits:
    priority: P2
    requires: [graph-block-write]
    checks:
      - tests/test_regenerate_blocks.py::test_the_workflow_pushes_with_an_app_token_to_same_repository_pull_requests
      - tests/test_regenerate_blocks.py::test_the_script_leaves_this_repository_unchanged
      - tests/test_regenerate_blocks.py::test_a_hash_that_was_current_follows_the_regenerated_file
      - tests/test_regenerate_blocks.py::test_a_hash_a_person_left_stale_is_not_refreshed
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
  closes work that a test can check ([cited tests](../github-sync.md#cited-tests)).
- `unrouted-steps` warns about a step whose issue no proof can close: `ubiq check` reports
  [W017](../spec.md#diagnostics), and the sync warns about a step with a `pr` and no `issue`
  while an open issue carries its marker. `UNROUTED_STEPS` in
  [test_unrouted_steps.py](../../tests/test_unrouted_steps.py) lists the steps of this repository
  that W017 reports today, so a new one fails the tests until it is added there on purpose.
- `rate-limit-errors` names a GitHub rate-limit refusal with the quota left and its reset
  time, so a failed sync check says why it could not read the issues.
- `ready-work-report` adds `ubiq next`, a deterministic report of the work that can start.
  For each plan it lists the open steps whose `requires` are all done, marks a step that an
  open pull request already covers (the step's `pr`, or an open pull request whose head is
  the step's `branch`), and lists the steps of proposed plans that have no issue. It is a
  report and never fails. `ubiq query` ([query](../query.md)) cannot express it: it selects
  records from configured `x-ubiq.collections` by exact field values and follows one declared
  relationship, so it neither reads plan steps nor works out which prerequisites are done,
  and it reads no pull requests. `ubiq plan --next` is a different report: the features a
  repository has not adopted.
- `environment-doctor` adds `ubiq doctor`, which fails when the running `ubiq` is imported
  from somewhere other than the checkout's `src/`, for example a non-editable install that
  shadows the editable one. Pull request #442 proposes `scripts/dev-env.sh`, which makes the
  same import check while it sets up a worktree's virtual environment. `ubiq doctor` does not
  depend on it: it checks whichever environment runs it, and the script could call it once
  both exist.
- `graph-click-targets` makes a diagram node open its record on github.com. GitHub draws a
  Mermaid diagram in a frame on another host, so a relative `click` target left the
  repository. Record maps and `ubiq graph --format mermaid` write absolute addresses on the
  default branch when `sync.repo` names the repository
  ([Mermaid blocks](../spec.md#mermaid-blocks)).
- `overlap-variants` makes `ubiq overlap` report the wordings of a passage whose copies
  drifted, with the locations of each, so a rule that changed in some copies only shows
  without a manual diff. It came from a read-only trial on another repository, where a
  hardened instruction had reached 8 of 13 copies. The first version also lists passages
  whose wordings differ on purpose, so its output is a lead to read.
- `regenerate-blocks-after-web-edits` covers an edit made in GitHub's web editor: nobody
  runs `ubiq maps --write` there, so a generated block goes stale and `ubiq check` reports
  W016 or W009 until someone regenerates it in a checkout. The
  [regenerate-blocks workflow](../../.github/workflows/regenerate-blocks.yml) runs
  [regenerate_blocks.py](../../scripts/regenerate_blocks.py) on each pull request of this
  repository and commits the rewritten blocks to its branch. It pushes with a GitHub App
  token, because a commit pushed with the workflow's own token starts no checks, and it is
  skipped until the variable `UBIQ_APP_ID` and the secret `UBIQ_APP_PRIVATE_KEY` exist. A
  regenerated file that an evidence record pins gets its hash refreshed only when the hash
  matched before the rewrite, so a file a person edited still reports E010. Open:
  `ubiq:related` blocks have no `--write`, and nobody can compute an evidence hash in the
  web editor, so a hand edit to a pinned goal still needs a checkout.
- `graph-block-write` adds `ubiq graph --write`, which rewrites every stale `ubiq:graph`
  block, as `ubiq maps --write` does for record maps. Regeneration from CI needs it.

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
  click github_sync "https://github.com/Ltilak13/ubiq/blob/HEAD/src/ubiq/features/github-sync.md"
  click plan_records "https://github.com/Ltilak13/ubiq/blob/HEAD/src/ubiq/features/plan-records.md"
  click step_pr_drift "https://github.com/Ltilak13/ubiq/blob/HEAD/src/ubiq/features/step-pr-drift.md"
```

<!-- /ubiq:graph -->

## Status of this record

[The plan schema](../../.ubiq/schemas/plan.json) validates this record, and
`ubiq sync github` mirrors its steps. The `pr` of a step is still written by
hand: record it in the pull request that opens it, and check merged steps
against GitHub when the plan changes (#184 tracks deriving it).
