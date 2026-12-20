---
name: derived-built
status: active
steps:
  derived-built-decision:
    decides: derived-built
    requires: []
    branch: claude/trusting-cannon-dckwfn-derived-built-decision
    base: main
    pr: 1003
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision derived-built by merging pull request 1003."
      at: e9ce1b053ac7f7ca77a97fb8a7ae56cbf0545dc2
      date: 2026-12-20
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  derived-built-column:
    requires: [derived-built-decision]
    branch: claude/trusting-cannon-dckwfn-derived-built
    base: claude/trusting-cannon-dckwfn-derived-built-decision
    pr: 1002
    checks:
      - tests/test_decision_records.py:
          - test_built_counts_the_steps_that_require_the_step_that_tracks_the_decision
          - test_a_step_builds_the_decision_through_other_building_steps_and_from_another_plan
          - test_a_step_that_tracks_another_decision_builds_none_and_its_steps_build_its_own_decision
          - test_two_steps_can_track_one_decision_and_a_building_step_counts_once
          - test_a_partial_step_is_not_built_and_a_tracking_step_that_cites_tests_builds_its_decision
          - test_built_true_says_yes_for_a_decision_that_no_step_builds_and_no_step_means_no
          - test_a_decision_that_steps_build_does_not_set_built
          - test_built_is_only_true_and_no_record_of_this_repository_sets_it_beside_building_steps
          - test_the_list_goes_stale_when_a_building_step_lands
          - test_a_plan_step_names_the_decision_it_tracks_as_a_checked_reference
---

# Derive the Built column of the decision list

The decision list shows whether each accepted decision is built, from a `built` flag that
a person sets. The flag cannot show work in progress, and it goes stale. This plan decides
that the list derives the column from the plan steps that build each decision, and builds
that.

## Steps

- `derived-built-decision`: Accept or reject [decision 0049](../decisions/0049-derived-built.md),
  which derives the Built column from the plan steps that require the step that tracks a
  decision. A decision is a judgment, so the step is done with a `review` when the owner
  accepts it.
- `derived-built-column`: Add `decides` to a plan step, make the list count the building
  steps of each accepted decision, and name the decision on each step that tracks one. Accept
  only `true` for `built`, report it on a decision that steps build, and remove it from the
  records that do not need it.

A step gets `checks:` in the pull request that starts its work.
