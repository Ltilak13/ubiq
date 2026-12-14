---
name: checked-task-lists
requires: [composition-edges, checked-tables]
codes: [W026]
config: []
docs: docs/spec.md#checked-task-lists
summary: Hand-written task lists whose boxes are checked against a field of the records they name.
checks:
  - tests/test_checked_task_lists.py::test_a_box_that_agrees_with_its_record_passes_whatever_the_item_marker
  - tests/test_checked_task_lists.py::test_a_box_that_disagrees_with_its_record_is_reported_at_its_line
  - tests/test_checked_task_lists.py::test_without_done_a_box_asks_only_that_the_field_is_set
  - tests/test_checked_task_lists.py::test_items_may_name_the_entries_of_a_mapping_in_the_host_file
  - tests/test_checked_task_lists.py::test_an_unreadable_task_list_is_reported_and_a_fenced_marker_is_an_example
---

A task list between `<!-- ubiq:check as=tasks -->` markers claims a state: each item names one
record, and its box says whether a field of that record is done. `ubiq check` reports a box
that the record does not support and never rewrites the list. The marker is the one that
[checked-tables](checked-tables.md) owns, with `as=` to name the structure.
