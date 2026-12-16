---
name: checked-lists
requires: [composition-edges, checked-tables]
codes: [W025]
config: []
docs: docs/spec.md#checked-lists
summary: Hand-written numbered lists whose order is checked against the edges between the records they name.
checks:
  - tests/test_checked_lists.py::test_items_resolve_by_link_code_emphasis_or_text_and_a_requirement_comes_first
  - tests/test_checked_lists.py::test_an_item_that_comes_before_what_it_requires_is_reported_at_its_line
  - tests/test_checked_lists.py::test_a_path_through_a_record_the_list_omits_still_counts
  - tests/test_checked_lists.py::test_complete_reports_a_record_that_the_list_omits_at_the_marker
  - tests/test_checked_lists.py::test_items_may_name_the_entries_of_a_mapping_in_the_host_file
  - tests/test_checked_lists.py::test_an_unreadable_list_is_reported_and_a_fenced_marker_is_an_example
---

A numbered list between `<!-- ubiq:check as=ordered -->` markers claims an order: each item
names one record, and no item comes before a record that an edge of the stated kind reaches
from it. `complete=true` also requires the list to name every record of a stated set. `ubiq
check` reports an item that the records do not support and never rewrites the list. The marker
is the one that [checked-tables](checked-tables.md) owns, with `as=` to name the structure.
