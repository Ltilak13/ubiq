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
---

A table between `<!-- ubiq:check -->` markers is a set of claims: each row names one
record, and each mapped column holds one of its frontmatter values or the records that
one of its edges leads to. `ubiq check` reports a row that the records do not support and
never rewrites the table.
