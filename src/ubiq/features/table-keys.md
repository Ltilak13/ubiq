---
name: table-keys
requires: [checked-tables, graph-blocks]
codes: [W028]
config: []
docs: docs/spec.md#table-keys
summary: Every table that ubiq generates or checks has a key, and no two of its rows share it.
checks:
  - tests/test_table_keys.py::test_a_repeated_first_column_is_reported_at_the_later_row
  - tests/test_table_keys.py::test_a_declared_key_of_several_columns_allows_a_repeated_first_column
  - tests/test_table_keys.py::test_generated_blocks_pairs_and_the_support_table_use_their_own_key
  - tests/test_table_keys.py::test_lists_unmarked_tables_fenced_markers_and_unclosed_blocks_are_not_checked
  - tests/test_table_keys.py::test_check_reports_w028_in_a_repository
  - tests/test_table_keys.py::test_no_marked_table_in_this_repository_repeats_a_key
---

A table between ubiq markers, generated or [checked](checked-tables.md), names one thing per row
by its key. The key is the first column, the columns that a checked table's `key=` names, or the
columns that a generated block declares, such as Runtime and Version for the support matrix.
`ubiq check` reports a row whose key an earlier row already has, as decision
[0029](../../../docs/decisions/0029-table-keys.md) requires. A table outside any marker is not
checked.
