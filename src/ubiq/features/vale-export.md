---
name: vale-export
requires: [glossary]
codes: [W030]
config: []
docs: docs/spec.md#vale-export
summary: Export the glossary as a Vale accept list and a substitution style from each record's use_instead words.
checks:
  - tests/test_vale_export.py::test_the_accept_list_has_each_spelling_of_each_term_and_alias_once_and_sorted
  - tests/test_vale_export.py::test_the_swap_style_maps_each_use_instead_word_to_its_term_as_written
  - tests/test_vale_export.py::test_an_overlay_adds_use_instead_words_to_the_record
  - tests/test_vale_export.py::test_a_use_instead_word_that_is_an_alias_or_term_is_reported
  - tests/test_vale_export.py::test_a_use_instead_word_that_two_records_list_is_reported_once_whatever_its_case
  - tests/test_vale_ci.py::test_the_vale_job_runs_the_script_on_the_top_of_a_stack_after_ubiq_check
---

`ubiq terms --format vale-vocab` prints a Vale vocabulary `accept.txt` of each term and alias,
and `--format vale-swap` prints a `substitution` style from the `use_instead` words of the
records, as decision 0032 chose. W030
reports a `use_instead` word that is also a term or alias, or that two records list. The
`vale` job of CI runs both exports and Vale on this repository's live docs.
