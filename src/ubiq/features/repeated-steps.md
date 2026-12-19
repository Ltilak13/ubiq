---
name: repeated-steps
requires: []
codes: [W032]
config: []
docs: docs/spec.md#repeated-steps
summary: Report the context steps that every scenario of a feature or rule repeats, which belong in a Background.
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

`ubiq check` reports W032 when every scenario of a feature or rule starts with the same context
steps, in the `.feature` files and the `gherkin` fences of the Markdown files that `docs:` selects.
[Decision 0041](../../../docs/decisions/0041-repeated-steps.md) gives the rules.
