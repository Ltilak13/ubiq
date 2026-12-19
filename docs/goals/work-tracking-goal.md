---
name: work-tracking-goal
status: active
summary: Issues, priority, order, and pull requests as frontmatter facts that GitHub mirrors
criteria:
  AC1:
    checks:
      - tests/test_tracking.py::test_schemas_reference_the_tracking_fields_instead_of_copying_them
      - tests/test_tracking.py::test_missing_target_is_e006_at_the_field
      - tests/test_requires_cycles.py::test_a_requires_cycle_fails_check_and_names_it
      - tests/test_part_of.py::test_more_than_one_part_of_target_fails_check_with_its_location
    support:
    - feature: tracking-fields
      implementation:
        path: .ubiq/schemas/tracking.yaml
        anchor: 'part_of:'
      check:
        path: tests/test_part_of.py
        anchor: def test_more_than_one_part_of_target_fails_check_with_its_location(
    issues: [120]
  AC2:
    checks:
      - tests/test_priority_label.py::test_new_issue_is_created_with_its_priority_label
      - tests/test_priority_label.py::test_changing_priority_is_one_label_change_that_leaves_other_labels
      - tests/test_requires_links.py::test_adding_a_requires_entry_links_the_blocker_by_its_numeric_id
      - tests/test_requires_links.py::test_removing_a_requires_entry_unlinks_it_and_a_matching_link_is_noop
      - tests/test_plan_records.py::test_a_hand_added_blocked_by_link_on_a_step_is_drift
      - tests/test_part_of.py::test_new_issue_carries_its_parent
      - tests/test_part_of.py::test_tracked_issue_that_is_not_a_sub_issue_is_linked_and_it_is_drift
      - tests/test_sync.py::test_met_criterion_closes_open_listed_and_marked_issues_only
      - tests/test_sync.py::test_planning_is_idempotent_after_its_own_actions
      - tests/test_priority_label.py::test_planning_is_idempotent_after_applying_the_labels
    support:
    - feature: github-sync
      implementation:
        path: src/ubiq/tracking/sync.py
        anchor: def plan(
      check:
        path: tests/test_sync.py
        anchor: def test_planning_is_idempotent_after_its_own_actions(
    - feature: plan-records
      implementation:
        path: src/ubiq/tracking/sync.py
        anchor: def _fact_requires(
      check:
        path: tests/test_plan_records.py
        anchor: def test_a_hand_added_blocked_by_link_on_a_step_is_drift(
    issues: [119, 121, 122, 123, 124, 150]
  AC3:
    support:
    - feature: github-sync
      implementation:
        path: src/ubiq/tracking/sync.py
        anchor: def drift(
      check:
        path: tests/test_sync.py
        anchor: def test_check_exits_nonzero_on_drift_and_zero_when_in_sync(
    - feature: github-sync
      implementation:
        path: .github/workflows/ci.yml
        anchor: 'sync-check:'
      check:
        path: tests/test_sync.py
        anchor: def test_pull_request_workflow_checks_base_code_and_previews_head_code(
    - feature: github-sync
      implementation:
        path: src/ubiq/tracking/sync.py
        anchor: "('pending on the base',"
      check:
        path: tests/test_sync.py
        anchor: def test_pull_request_workflow_checks_base_code_and_previews_head_code(
    issues: [171]
    checks:
      - tests/test_sync.py::test_check_exits_nonzero_on_drift_and_zero_when_in_sync
      - tests/test_sync.py::test_pull_request_workflow_checks_base_code_and_previews_head_code
      - tests/test_sync.py::test_main_is_checked_for_drift_every_night_and_drift_fails_the_run
  AC4:
    checks:
      - tests/test_pr_stacks.py::test_a_wrong_base_is_a_stack_finding_and_drift
    support:
    - feature: tracking-fields
      implementation:
        path: src/ubiq/tracking/sync.py
        anchor: def _stack_findings(
      check:
        path: tests/test_pr_stacks.py
        anchor: def test_a_wrong_base_is_a_stack_finding_and_drift(
    issues: [125]
  AC5:
    assessment: partial
    support:
    - feature: github-sync
      implementation:
        path: src/ubiq/tracking/sync.py
        anchor: def backed_issue_numbers(
      check:
        path: tests/test_sync.py
        anchor: def test_open_issues_that_no_record_names_are_listed_as_unbacked_and_are_not_drift(
    gap: "Each open issue is named by a record, or the dry run lists it as unbacked. An unbacked issue is listed, not drift, so `--check` still passes when someone files an issue that no record names. The criterion stays `partial` until `--check` passes on `main` and a reviewer judges it."
    untestable: "Whether `ubiq sync github --check` passes on `main` depends on the live issues on GitHub, not on code that a test runs."
    issues: [127]
  AC6:
    checks:
      - tests/test_sync.py::test_check_baseline_fails_only_on_new_differences_that_a_sync_cannot_fix
      - tests/test_sync.py::test_pull_request_workflow_checks_base_code_and_previews_head_code
    priority: P2
    support:
    - feature: github-sync
      implementation:
        path: src/ubiq/tracking/sync.py
        anchor: def _compare_drift(
      check:
        path: tests/test_sync.py
        anchor: def test_check_baseline_fails_only_on_new_differences_that_a_sync_cannot_fix(
    - feature: github-sync
      implementation:
        path: .github/workflows/ci.yml
        anchor: 'name: Fail on drift that the pull request adds'
      check:
        path: tests/test_sync.py
        anchor: def test_pull_request_workflow_checks_base_code_and_previews_head_code(
  AC7:
    checks:
      - tests/test_proof.py::test_this_repository_cites_only_tests_that_exist_and_judges_only_what_no_test_can
      - tests/test_proof.py::test_a_review_cannot_stand_in_for_cited_tests
      - tests/test_proof_check.py::test_a_cited_test_that_does_not_exist_is_e020
      - tests/test_proof_check.py::test_a_review_alone_must_say_why_no_test_can_prove_it
    edits:
      - test: tests/test_proof.py::test_this_repository_cites_only_tests_that_exist_and_judges_only_what_no_test_can
        why: "now passes the Index alone to defined, tracked_kinds_and_records, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
  AC8:
    checks:
      - tests/test_advances.py::test_needs_attention_names_the_step_goal_criterion_and_proof_when_a_proved_step_leaves_the_criterion_unmet
      - tests/test_advances.py::test_needs_attention_is_silent_when_the_criterion_is_held
      - tests/test_advances.py::test_needs_attention_is_silent_while_the_step_is_unproved
      - tests/test_advances.py::test_needs_attention_is_silent_while_the_criterion_has_no_results
      - tests/test_advances.py::test_check_does_not_count_needs_attention_as_drift
      - tests/test_advances.py::test_the_baseline_comparison_does_not_count_needs_attention
      - tests/test_advances.py::test_apply_does_not_exit_one_for_needs_attention
      - tests/test_advances.py::test_a_missing_goal_is_e006_at_the_goal_field
      - tests/test_advances.py::test_a_missing_criterion_is_e006_at_the_entry
    edits:
      - test: tests/test_advances.py::test_apply_does_not_exit_one_for_needs_attention
        why: "Decision 0040 moves the module this test reads into `ubiq.tracking`; only the import or path changed."
  AC10:
    checks:
      - tests/test_plan_closes_issue.py::test_a_finished_plan_left_active_is_a_note_and_not_drift
      - tests/test_plan_closes_issue.py::test_check_names_a_finished_plan_left_active_without_counting_it
      - tests/test_plan_closes_issue.py::test_apply_does_not_exit_one_for_a_finished_plan_left_active
    edits:
      - test: tests/test_plan_closes_issue.py::test_apply_does_not_exit_one_for_a_finished_plan_left_active
        why: "Decision 0040 moves the module this test reads into `ubiq.tracking`; only the import or path changed."
  AC9:
    assessment: unassessed
    requires: [pr-body-check]
    support: []
    gap: "No check reads a pull request description. #416's description left out #142, which its merge closes, and #400's said \"Part of #379\" while its record closes #379. The planned pr-body-check feature tracks the work."
  AC11:
    assessment: unassessed
    support: []
    gap: An agent that needs the owner's judgment asks in a chat or a pull request comment, and nothing records the question, its options, or what waits on it. The proposed decision-queue plan sequences the work.
  AC12:
    assessment: unassessed
    support: []
    gap: No check notices a partial criterion or a stalled step that no filed question explains. The proposed decision-queue plan sequences the work.
  AC13:
    assessment: unassessed
    support: []
    gap: "`ubiq next` lists the plan steps an agent can start, but nothing lists what waits on the owner: decisions, pull requests to review, and judgments. The proposed decision-queue plan sequences the work."
  AC14:
    priority: P2
    checks:
      - tests/test_landed_steps.py::test_set_status_replaces_the_top_level_status_only
      - tests/test_landed_steps.py::test_record_prs_marks_an_active_plan_done_when_every_step_is_proved
      - tests/test_landed_steps.py::test_record_prs_ships_a_planned_feature_whose_proof_passed
    edits:
      - test: tests/test_landed_steps.py::test_set_status_replaces_the_top_level_status_only
        why: "Decision 0040 moves the module this test reads into `ubiq.tracking`; only the import or path changed."
---

# Goal: work tracking from frontmatter

This goal defines outcomes and acceptance evidence for issue #118, whose spec
says it becomes a goal record so that it tracks itself. The
[frontmatter-tracking](../plans/done/frontmatter-tracking.md) plan sequences the work. Facts about the work
(its issue, priority, order, parent, and pull requests) live in frontmatter, and
GitHub issues are a checked mirror.

This record is `active`; #127 asks for it. AC1–AC5 carry no `priority`, so the sync
opens no issue for them; AC6 is scheduled, AC7, AC8, AC10, and AC14 are proved by the tests they cite, and AC9
waits on the planned [pr-body-check](../../src/ubiq/features/pr-body-check.md) feature, whose issue the sync opens.
See [GitHub sync](../github-sync.md) for the mirror. Step `sync-check-pr-drift` of the [init-apply plan](../plans/done/init-apply.md) built part of AC6; the
criterion's `gap` names what remains.
AC11–AC13 carry no `priority`; the proposed [decision-queue plan](../plans/decision-queue.md)
sequences them.
AC14 replaced AC10's rule that a person decides when a plan is finished.

## Objective

An agent reads what to do next from the repository alone, and a maintainer reading
GitHub sees only facts that a record states.

## Acceptance evidence

The goal is achieved when:

1. AC1: Each tracking fact (`issue`, `priority`, `requires`, `part_of`, `pr`) has one home in a record's frontmatter, and `ubiq check` rejects a missing target, a `requires` cycle, and a second `part_of` target.
2. AC2: `ubiq sync github` mirrors priority, order, containment, and state from records to issues, and a second run makes no change.
3. AC3: A mirrored fact edited on GitHub is reported as drift on every pull request and on main.
4. AC4: A pull request that implements a record is stacked on the pull request of each record it requires, and a mismatch is reported.
5. AC5: Every open issue is backed by a record, or the dry run lists it as unbacked, and `ubiq sync github --check` passes on main.
6. AC6: When a merge adds or changes records whose issues the apply run on `main` has not reached yet, a pull request's sync check reports those differences as pending instead of drift, and passes once that apply run completes.
7. AC7: Every record the sync closes is proved by tests or scenarios that CI runs, or by a review that says why no test can prove it, and `ubiq check` fails on a cited test that does not exist.
8. AC8: A plan step can name the goal criteria it advances, and `ubiq check` rejects a goal or criterion that does not exist; when such a step is proved while a criterion it names is neither met nor deferred, the sync reports `needs-attention` with the step, the criterion, and the step's proof, and the report is never drift.
9. AC9: The sync reports a pull request description that says it closes an issue its merge will not close, that omits an issue its merge closes through a record's `pr`, whose `Contains:` line disagrees with the open pull requests its head branch contains and its base branch does not, or that has a relative link that does not resolve on its head branch. The report never fails a check.
10. AC10: When every step of a plan is proved and its status is not `done`, the sync names the plan until the `record-prs` job writes its `done` (AC14), and the note is never drift: it does not fail the apply run on `main` or any pull request's check.
11. AC11: An agent files each open decision as a record with its options, the option it recommends, and the evidence for that pick, and the plan step or criterion that waits on it names it. `ubiq next --owner` presents the open decisions, most blocking first, and no `ubiq decide` command exists. The owner's merge of the pull request that proposes a decision records the pick as an accepted decision, after which `ubiq next` lists the steps that waited on it as ready. The owner writes no issue, comment, or record.
12. AC12: `ubiq check` warns about a partial criterion that no open plan step advances, and about a stalled plan step, when neither names a filed decision.
13. AC13: `ubiq next --owner` lists what waits on the owner, most blocking first: the decisions to make, the pull requests to review, and the judgments only the owner can make, each with the command an agent runs to act on the owner's answer.
14. AC14: When every proof of a plan or a feature passes on `main`, a sync job writes `status: done` into the plan or `status: shipped` into the feature, as `record-prs` writes `pr`. It never writes a plan or feature again once it is `done` or `shipped`.

Each evidence diagram shows what a criterion tracks and what evidence its
record cites. The issue links track the work. The criterion's cited tests
decide whether it holds. Refresh these views with `ubiq maps --write`.

<details>
<summary>AC1 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC1 base=50a674fe98f2 -->
```mermaid
flowchart TD
  accTitle: Does work-tracking-goal meet AC1, and what supports it?
  accDescr {
    AC1 is checked by cited tests.
    Tracked by issue #120.
    Supported by tracking-fields, which cites tests/test_part_of.py test_more_than_one_part_of_target_fails_check_with_its_location.
  }
  goal["work-tracking-goal"]
  criterion["AC1 (checked by cited tests)"]
  issue_120["Tracking issue #35;120"]
  feature_1["tracking-fields"]
  check_1["tests/test_part_of.py#35;def test_more_than_one_part_of_target_fails_check_with_its_location("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_120
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click issue_120 "https://github.com/Ltilak13/ubiq/issues/120"
  click feature_1 "../../src/ubiq/features/tracking-fields.md"
  click check_1 "../../tests/test_part_of.py#L48"
```

**Open the records**

- [Tracking issue #120](https://github.com/Ltilak13/ubiq/issues/120)
- [tracking-fields](../../src/ubiq/features/tracking-fields.md)
- [tests/test_part_of.py#def test_more_than_one_part_of_target_fails_check_with_its_location(](../../tests/test_part_of.py#L48)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC2 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC2 base=402d809aa27b -->
```mermaid
flowchart TD
  accTitle: Does work-tracking-goal meet AC2, and what supports it?
  accDescr {
    AC2 is checked by cited tests.
    Tracked by issue #119, issue #121, issue #122, issue #123, issue #124 and issue #150.
    Supported by github-sync, which cites tests/test_sync.py test_planning_is_idempotent_after_its_own_actions.
    Supported by plan-records, which cites tests/test_plan_records.py test_a_hand_added_blocked_by_link_on_a_step_is_drift.
  }
  goal["work-tracking-goal"]
  criterion["AC2 (checked by cited tests)"]
  issue_119["Tracking issue #35;119"]
  issue_121["Tracking issue #35;121"]
  issue_122["Tracking issue #35;122"]
  issue_123["Tracking issue #35;123"]
  issue_124["Tracking issue #35;124"]
  issue_150["Tracking issue #35;150"]
  feature_1["github-sync"]
  check_1["tests/test_sync.py#35;def test_planning_is_idempotent_after_its_own_actions("]
  feature_2["plan-records"]
  check_2["tests/test_plan_records.py#35;def test_a_hand_added_blocked_by_link_on_a_step_is_drift("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_119
  criterion -->|tracked by| issue_121
  criterion -->|tracked by| issue_122
  criterion -->|tracked by| issue_123
  criterion -->|tracked by| issue_124
  criterion -->|tracked by| issue_150
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_2
  click issue_119 "https://github.com/Ltilak13/ubiq/issues/119"
  click issue_121 "https://github.com/Ltilak13/ubiq/issues/121"
  click issue_122 "https://github.com/Ltilak13/ubiq/issues/122"
  click issue_123 "https://github.com/Ltilak13/ubiq/issues/123"
  click issue_124 "https://github.com/Ltilak13/ubiq/issues/124"
  click issue_150 "https://github.com/Ltilak13/ubiq/issues/150"
  click feature_1 "../../src/ubiq/features/github-sync.md"
  click check_1 "../../tests/test_sync.py#L188"
  click feature_2 "../../src/ubiq/features/plan-records.md"
  click check_2 "../../tests/test_plan_records.py#L326"
```

**Open the records**

- [Tracking issue #119](https://github.com/Ltilak13/ubiq/issues/119)
- [Tracking issue #121](https://github.com/Ltilak13/ubiq/issues/121)
- [Tracking issue #122](https://github.com/Ltilak13/ubiq/issues/122)
- [Tracking issue #123](https://github.com/Ltilak13/ubiq/issues/123)
- [Tracking issue #124](https://github.com/Ltilak13/ubiq/issues/124)
- [Tracking issue #150](https://github.com/Ltilak13/ubiq/issues/150)
- [github-sync](../../src/ubiq/features/github-sync.md)
- [tests/test_sync.py#def test_planning_is_idempotent_after_its_own_actions(](../../tests/test_sync.py#L188)
- [plan-records](../../src/ubiq/features/plan-records.md)
- [tests/test_plan_records.py#def test_a_hand_added_blocked_by_link_on_a_step_is_drift(](../../tests/test_plan_records.py#L326)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC3 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC3 base=587b36fd5e4e -->
```mermaid
flowchart TD
  accTitle: Does work-tracking-goal meet AC3, and what supports it?
  accDescr {
    AC3 is checked by cited tests.
    Tracked by issue #171.
    Supported by github-sync, which cites tests/test_sync.py test_check_exits_nonzero_on_drift_and_zero_when_in_sync.
    Supported by github-sync, which cites tests/test_sync.py test_pull_request_workflow_checks_base_code_and_previews_head_code.
    Supported by github-sync, which cites tests/test_sync.py test_pull_request_workflow_checks_base_code_and_previews_head_code.
  }
  goal["work-tracking-goal"]
  criterion["AC3 (checked by cited tests)"]
  issue_171["Tracking issue #35;171"]
  feature_1["github-sync"]
  check_1["tests/test_sync.py#35;def test_check_exits_nonzero_on_drift_and_zero_when_in_sync("]
  check_2["tests/test_sync.py#35;def test_pull_request_workflow_checks_base_code_and_previews_head_code("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_171
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click issue_171 "https://github.com/Ltilak13/ubiq/issues/171"
  click feature_1 "../../src/ubiq/features/github-sync.md"
  click check_1 "../../tests/test_sync.py#L377"
  click check_2 "../../tests/test_sync.py#L555"
```

**Open the records**

- [Tracking issue #171](https://github.com/Ltilak13/ubiq/issues/171)
- [github-sync](../../src/ubiq/features/github-sync.md)
- [tests/test_sync.py#def test_check_exits_nonzero_on_drift_and_zero_when_in_sync(](../../tests/test_sync.py#L377)
- [tests/test_sync.py#def test_pull_request_workflow_checks_base_code_and_previews_head_code(](../../tests/test_sync.py#L555)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC4 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC4 base=3d519150a47b -->
```mermaid
flowchart TD
  accTitle: Does work-tracking-goal meet AC4, and what supports it?
  accDescr {
    AC4 is checked by cited tests.
    Tracked by issue #125.
    Supported by tracking-fields, which cites tests/test_pr_stacks.py test_a_wrong_base_is_a_stack_finding_and_drift.
  }
  goal["work-tracking-goal"]
  criterion["AC4 (checked by cited tests)"]
  issue_125["Tracking issue #35;125"]
  feature_1["tracking-fields"]
  check_1["tests/test_pr_stacks.py#35;def test_a_wrong_base_is_a_stack_finding_and_drift("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_125
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click issue_125 "https://github.com/Ltilak13/ubiq/issues/125"
  click feature_1 "../../src/ubiq/features/tracking-fields.md"
  click check_1 "../../tests/test_pr_stacks.py#L51"
```

**Open the records**

- [Tracking issue #125](https://github.com/Ltilak13/ubiq/issues/125)
- [tracking-fields](../../src/ubiq/features/tracking-fields.md)
- [tests/test_pr_stacks.py#def test_a_wrong_base_is_a_stack_finding_and_drift(](../../tests/test_pr_stacks.py#L51)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC5 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC5 base=351a1ca9000a -->
```mermaid
flowchart TD
  accTitle: Does work-tracking-goal meet AC5, and what supports it?
  accDescr {
    AC5 is partial.
    Tracked by issue #127.
    Supported by github-sync, which cites tests/test_sync.py test_open_issues_that_no_record_names_are_listed_as_unbacked_and_are_not_drift.
  }
  goal["work-tracking-goal"]
  criterion["AC5 (partial)"]
  issue_127["Tracking issue #35;127"]
  feature_1["github-sync"]
  check_1["tests/test_sync.py#35;def test_open_issues_that_no_record_names_are_listed_as_unbacked_and_are_not_drift("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_127
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click issue_127 "https://github.com/Ltilak13/ubiq/issues/127"
  click feature_1 "../../src/ubiq/features/github-sync.md"
  click check_1 "../../tests/test_sync.py#L255"
```

**Open the records**

- [Tracking issue #127](https://github.com/Ltilak13/ubiq/issues/127)
- [github-sync](../../src/ubiq/features/github-sync.md)
- [tests/test_sync.py#def test_open_issues_that_no_record_names_are_listed_as_unbacked_and_are_not_drift(](../../tests/test_sync.py#L255)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC6 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC6 base=ab89aa6a000c -->
```mermaid
flowchart TD
  accTitle: Does work-tracking-goal meet AC6, and what supports it?
  accDescr {
    AC6 is checked by cited tests.
    Supported by github-sync, which cites tests/test_sync.py test_check_baseline_fails_only_on_new_differences_that_a_sync_cannot_fix.
    Supported by github-sync, which cites tests/test_sync.py test_pull_request_workflow_checks_base_code_and_previews_head_code.
  }
  goal["work-tracking-goal"]
  criterion["AC6 (checked by cited tests)"]
  feature_1["github-sync"]
  check_1["tests/test_sync.py#35;def test_check_baseline_fails_only_on_new_differences_that_a_sync_cannot_fix("]
  check_2["tests/test_sync.py#35;def test_pull_request_workflow_checks_base_code_and_previews_head_code("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click feature_1 "../../src/ubiq/features/github-sync.md"
  click check_1 "../../tests/test_sync.py#L762"
  click check_2 "../../tests/test_sync.py#L555"
```

**Open the records**

- [github-sync](../../src/ubiq/features/github-sync.md)
- [tests/test_sync.py#def test_check_baseline_fails_only_on_new_differences_that_a_sync_cannot_fix(](../../tests/test_sync.py#L762)
- [tests/test_sync.py#def test_pull_request_workflow_checks_base_code_and_previews_head_code(](../../tests/test_sync.py#L555)
<!-- /ubiq:map -->

</details>
