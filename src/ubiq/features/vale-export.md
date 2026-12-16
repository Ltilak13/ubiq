---
name: vale-export
requires: [glossary]
codes: [W030]
config: []
docs: docs/spec.md#vale-export
summary: Export the glossary as a Vale accept list and a substitution style from each record's use_instead words.
checks:
  - tests/test_vale_export.py::test_an_overlay_word_that_is_a_term_is_reported
  - tests/test_vale_export.py::test_a_use_instead_word_that_is_an_alias_or_term_is_reported
  - tests/test_vale_export.py::test_a_use_instead_word_that_two_records_list_is_reported_once_whatever_its_case
  - tests/test_vale_ci.py::test_the_vale_job_runs_the_script_on_the_top_of_a_stack_after_ubiq_check
  - tests/test_vale_ci.py::test_the_pin_is_not_a_ubiq_install_pin
  - tests/test_vale_ci.py::test_the_published_recipe_names_the_pinned_version
  - tests/test_vale_ci.py::test_this_repository_exports_a_valid_style_and_no_use_instead_word_conflicts
---

`ubiq terms --format vale-vocab` prints a Vale vocabulary `accept.txt` of each term and alias,
and `--format vale-swap` prints a `substitution` style from the `use_instead` words of the
records, as decision 0032 chose. W030
reports a `use_instead` word that is also a term or alias, or that two records list. The
`vale` job of CI runs both exports and Vale on this repository's live docs.
