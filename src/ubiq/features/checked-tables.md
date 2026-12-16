---
name: checked-tables
requires: [composition-edges]
codes: [W023]
config: []
docs: docs/spec.md#checked-tables
summary: Hand-written Markdown tables whose rows are checked against record fields and relationships.
checks:
  - tests/test_checked_tables.py::test_rows_resolve_records_field_values_and_edges
  - tests/test_checked_tables.py::test_a_wrong_value_a_missing_edge_and_an_unknown_record_point_at_their_rows
  - tests/test_checked_tables.py::test_complete_reports_a_recorded_edge_that_the_row_omits
  - tests/test_checked_tables.py::test_an_unreadable_table_is_reported_and_a_fenced_marker_is_an_example
  - tests/test_checked_tables.py::test_a_fixed_source_rows_resolve_and_ignore_links_to_non_records
  - tests/test_checked_tables.py::test_a_fixed_source_row_with_an_edge_the_record_lacks_is_reported_at_the_row
  - tests/test_checked_tables.py::test_a_fixed_source_complete_reports_a_missing_target_at_the_marker
  - tests/test_checked_tables.py::test_a_source_with_a_record_or_without_one_is_an_unreadable_table
  - tests/test_agents_routes_table.py::test_the_agents_table_is_marked_and_current
  - tests/test_agents_routes_table.py::test_a_route_the_table_lacks_and_a_row_the_frontmatter_lacks_are_reported
---

A table between `<!-- ubiq:check -->` markers is a set of claims: each row names one
record, and each mapped column holds one of its frontmatter values or the records that
one of its edges leads to. `ubiq check` reports a row that the records do not support and
never rewrites the table. A table whose rows are all edges of one record names that
record once with `source=self` or `source=NAME` instead of `record=`; a link to a file that
defines no record claims nothing there, and `complete=true` applies to the whole table.
