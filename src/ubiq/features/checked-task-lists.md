---
name: checked-task-lists
requires: [composition-edges, checked-tables]
codes: [W026]
config: []
docs: docs/spec.md#checked-task-lists
summary: Hand-written task lists whose boxes are checked against a field of the records they name, or against their cited tests.
checks:
  - tests/test_checked_task_lists.py::test_a_box_that_agrees_with_its_record_passes_whatever_the_item_marker
  - tests/test_checked_task_lists.py::test_a_box_that_disagrees_with_its_record_is_reported_at_its_line
  - tests/test_checked_task_lists.py::test_without_done_a_box_asks_only_that_the_field_is_set
  - tests/test_checked_task_lists.py::test_items_may_name_the_entries_of_a_mapping_in_the_host_file
  - tests/test_checked_task_lists.py::test_an_unreadable_task_list_is_reported_and_a_fenced_marker_is_an_example
  - tests/test_checked_task_lists.py::test_done_proved_checks_a_box_against_the_cited_tests_in_the_results
  - tests/test_checked_task_lists.py::test_without_results_a_proved_box_is_not_decided_but_its_item_must_resolve
  - tests/test_checked_task_lists.py::test_done_proved_takes_no_field_and_no_other_value
---

A task list between `<!-- ubiq:check as=tasks -->` markers claims a state: each item names one
record, and its box says whether a field of that record is done. With `done=proved` the box says
instead that every test the record cites passed, which `ubiq check --results FILE` decides. `ubiq
check` reports a box
that the record does not support and never rewrites the list. The marker is the one that
[checked-tables](checked-tables.md) owns, with `as=` to name the structure.
