---
name: checked-outlines
requires: [composition-edges, checked-tables]
codes: [W027]
config: []
docs: docs/spec.md#checked-outlines
summary: Documents whose headings are checked for the sections that a marker requires, in order.
checks:
  - tests/test_checked_outlines.py::test_a_document_with_the_sections_in_order_passes_and_other_sections_may_stand_between
  - tests/test_checked_outlines.py::test_a_missing_section_is_reported_at_the_document_and_a_misordered_one_at_its_heading
  - tests/test_checked_outlines.py::test_level_selects_the_headings_and_fenced_or_other_headings_are_not_sections
  - tests/test_checked_outlines.py::test_an_unreadable_outline_marker_is_reported_at_the_marker_and_a_fenced_one_is_an_example
---

A `<!-- ubiq:check as=outline -->` marker states which sections the documents it
selects have, and in what order. `ubiq check` reports a document that lacks a section or puts
two the wrong way round, at that document, and never rewrites a heading. The marker is the one
that [checked-tables](checked-tables.md) owns, with `as=` to name the structure.
