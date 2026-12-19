---
name: feature-interactions
status: done
issue: 156
steps:
  derive-interactions:
    issue: 157
    requires: []
    branch: claude/festive-shannon-vs6luk-derive-interactions
    base: main
    pr: 516
    checks:
      - tests/test_interactions.py::test_interaction_edges_are_derived_and_name_what_is_shared
      - tests/test_interactions.py::test_a_feature_that_shares_nothing_has_no_interactions
      - tests/test_interactions.py::test_a_walk_from_a_feature_shows_every_interaction_it_has
      - tests/test_interactions.py::test_interaction_output_is_deterministic
      - tests/test_interactions.py::test_a_marked_mermaid_block_draws_interactions
  report-change-impact:
    issue: 158
    requires: [derive-interactions]
    branch: claude/festive-shannon-vs6luk-report-change-impact
    base: claude/festive-shannon-vs6luk-derive-interactions
    pr: 517
    checks:
      - tests/test_feature_impact.py::test_a_changed_symbol_lists_its_feature_as_direct_and_dependents_as_indirect_with_the_path
      - tests/test_feature_impact.py::test_a_change_outside_any_symbol_involves_no_feature
      - tests/test_feature_impact.py::test_a_removed_symbol_and_an_edited_feature_record_are_direct
      - tests/test_feature_impact.py::test_the_report_lists_the_scenarios_and_tests_of_every_involved_feature
      - tests/test_feature_impact.py::test_ci_shows_the_feature_report_on_pull_requests_without_failing_the_job
  detect-pr-collisions:
    issue: 159
    requires: [report-change-impact, frontmatter-tracking/pr-stacks]
    branch: claude/brave-fermi-w3v31i-fi-detect-pr-collisions
    base: main
    pr: 783
    checks:
      - tests/test_collisions.py::test_two_pull_requests_adding_the_same_code_are_reported_with_both_numbers
      - tests/test_collisions.py::test_shared_features_and_symbols_are_reported_with_the_shared_item_named
      - tests/test_collisions.py::test_ci_and_the_scheduled_drift_job_report_the_collisions_without_failing
  map-breaking-changes:
    issue: 160
    requires: [report-change-impact, no-code-dogfood/criterion-scenarios]
    branch: claude/brave-fermi-w3v31i-fi-map-breaking-changes
    base: claude/brave-fermi-w3v31i-fi-detect-pr-collisions
    pr: 782
    checks:
      - tests/test_breaking_changes.py::test_a_removed_required_parameter_is_breaking_under_its_feature_and_its_dependents
      - tests/test_breaking_changes.py::test_each_change_that_breaks_a_caller_is_named_and_a_compatible_one_is_not
      - tests/test_breaking_changes.py::test_a_failing_scenario_is_reported_under_the_feature_that_owns_it
      - tests/test_breaking_changes.py::test_a_failing_cited_test_is_reported_and_passing_results_report_nothing
      - tests/test_breaking_changes.py::test_a_feature_that_only_interacts_with_the_owner_is_not_its_dependent
  declare-feature-conflicts:
    issue: 161
    requires: []
    branch: claude/festive-shannon-vs6luk-declare-feature-conflicts
    base: claude/festive-shannon-vs6luk-report-change-impact
    pr: 518
    checks:
      - tests/test_feature_conflicts.py::test_a_one_sided_conflicts_with_fails_check
      - tests/test_feature_conflicts.py::test_a_conflict_must_name_a_feature
      - tests/test_feature_impact.py::test_impact_flags_a_change_that_involves_both_conflicting_features
  show-failing-scenarios-in-ci:
    requires: [map-breaking-changes]
    branch: claude/brave-fermi-w3v31i-fi-show-failing-scenarios-in-ci
    base: claude/brave-fermi-w3v31i-fi-map-breaking-changes
    pr: 815
    checks:
      - tests/test_feature_impact_workflow.py::test_feature_impact_reads_the_head_results_that_an_earlier_step_wrote
      - tests/test_feature_impact_workflow.py::test_feature_impact_adds_no_api_read
  direct-interaction-dependents:
    requires: [report-change-impact]
    branch: claude/brave-fermi-w3v31i-fi-direct-interaction-dependents
    base: claude/brave-fermi-w3v31i-fi-show-failing-scenarios-in-ci
    pr: 814
    checks:
      - tests/test_breaking_changes.py::test_a_feature_that_only_interacts_with_the_owner_is_not_its_dependent
      - tests/test_breaking_changes.py::test_a_feature_that_requires_an_interacting_feature_is_not_a_dependent
---

# Feature interactions and change impact

AC9 of the [code-records-goal](../../goals/code-records-goal.md) covers interactions derived from
records. The [feature interactions decision](../../decisions/0004-feature-interactions.md)
distinguishes derived interactions from declared conflicts.

Dependencies outside this plan are symbol ownership (#155) for deriving
interactions, PR tracking (#125) for collision detection, scenario results
(#67) for mapping breaking changes, and tracking fields (#120) for declaring
feature conflicts.

## Follow-up steps

Two steps came out of the review of the breaking-changes and collisions pull requests.

- `show-failing-scenarios-in-ci`: the feature impact report reads failing scenarios and
  cited tests from a results file, but no workflow passes `--results`, so CI never shows
  a failing scenario under the feature that owns it. Pass `--results` in a CI workflow, and
  cover it with a test of the workflow.
- `direct-interaction-dependents`: an `interacts` edge is symmetric, so a feature that only
  interacts with a changed feature counts as its dependent, and so does each feature that
  interacts with that one. Make the dependents of a feature follow directed edges only, and
  never walk an `interacts` edge transitively.

## Step map

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. The links below the
diagram open the tracked steps and prerequisite plans. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=0aab6ce4bc54 -->
```mermaid
flowchart LR
  accTitle: Which feature-interactions steps wait on which?
  accDescr {
    feature-interactions has 7 steps.
    No prerequisites: declare-feature-conflicts and derive-interactions.
    detect-pr-collisions waits on frontmatter-tracking/pr-stacks and report-change-impact.
    direct-interaction-dependents waits on report-change-impact.
    map-breaking-changes waits on no-code-dogfood/criterion-scenarios and report-change-impact.
    report-change-impact waits on derive-interactions.
    show-failing-scenarios-in-ci waits on map-breaking-changes.
    Nothing waits on declare-feature-conflicts, detect-pr-collisions, direct-interaction-dependents and show-failing-scenarios-in-ci.
    Implemented by pull requests: declare-feature-conflicts (#518), derive-interactions (#516), detect-pr-collisions (#783), direct-interaction-dependents (#814), map-breaking-changes (#782), report-change-impact (#517) and show-failing-scenarios-in-ci (#815).
  }
  ext_1["frontmatter-tracking/pr-stacks"]
  ext_2["no-code-dogfood/criterion-scenarios"]
  step_1["declare-feature-conflicts (#35;161)"]
  step_2["derive-interactions (#35;157)"]
  step_3["detect-pr-collisions (#35;159)"]
  step_4["direct-interaction-dependents"]
  step_5["map-breaking-changes (#35;160)"]
  step_6["report-change-impact (#35;158)"]
  step_7["show-failing-scenarios-in-ci"]
  pr_518["Pull request #35;518"]
  pr_516["Pull request #35;516"]
  pr_783["Pull request #35;783"]
  pr_814["Pull request #35;814"]
  pr_782["Pull request #35;782"]
  pr_517["Pull request #35;517"]
  pr_815["Pull request #35;815"]
  ext_1 --> step_3
  step_6 --> step_3
  step_6 --> step_4
  ext_2 --> step_5
  step_6 --> step_5
  step_2 --> step_6
  step_5 --> step_7
  step_1 -->|implemented by| pr_518
  step_2 -->|implemented by| pr_516
  step_3 -->|implemented by| pr_783
  step_4 -->|implemented by| pr_814
  step_5 -->|implemented by| pr_782
  step_6 -->|implemented by| pr_517
  step_7 -->|implemented by| pr_815
  click ext_1 "frontmatter-tracking.md"
  click ext_2 "../no-code-dogfood.md"
  click step_1 "https://github.com/Ltilak13/ubiq/issues/161"
  click step_2 "https://github.com/Ltilak13/ubiq/issues/157"
  click step_3 "https://github.com/Ltilak13/ubiq/issues/159"
  click step_5 "https://github.com/Ltilak13/ubiq/issues/160"
  click step_6 "https://github.com/Ltilak13/ubiq/issues/158"
  click pr_518 "https://github.com/Ltilak13/ubiq/pull/518"
  click pr_516 "https://github.com/Ltilak13/ubiq/pull/516"
  click pr_783 "https://github.com/Ltilak13/ubiq/pull/783"
  click pr_814 "https://github.com/Ltilak13/ubiq/pull/814"
  click pr_782 "https://github.com/Ltilak13/ubiq/pull/782"
  click pr_517 "https://github.com/Ltilak13/ubiq/pull/517"
  click pr_815 "https://github.com/Ltilak13/ubiq/pull/815"
```

**Open the records**

- [frontmatter-tracking/pr-stacks](frontmatter-tracking.md)
- [no-code-dogfood/criterion-scenarios](../no-code-dogfood.md)
- [declare-feature-conflicts (#161)](https://github.com/Ltilak13/ubiq/issues/161)
- [derive-interactions (#157)](https://github.com/Ltilak13/ubiq/issues/157)
- [detect-pr-collisions (#159)](https://github.com/Ltilak13/ubiq/issues/159)
- [map-breaking-changes (#160)](https://github.com/Ltilak13/ubiq/issues/160)
- [report-change-impact (#158)](https://github.com/Ltilak13/ubiq/issues/158)
- [Pull request #518](https://github.com/Ltilak13/ubiq/pull/518)
- [Pull request #516](https://github.com/Ltilak13/ubiq/pull/516)
- [Pull request #783](https://github.com/Ltilak13/ubiq/pull/783)
- [Pull request #814](https://github.com/Ltilak13/ubiq/pull/814)
- [Pull request #782](https://github.com/Ltilak13/ubiq/pull/782)
- [Pull request #517](https://github.com/Ltilak13/ubiq/pull/517)
- [Pull request #815](https://github.com/Ltilak13/ubiq/pull/815)
<!-- /ubiq:map -->

</details>
