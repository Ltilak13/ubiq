---
name: identifier-vocabulary
status: active
steps:
  identifier-check:
    decides: identifier-vocabulary
    requires: []
    branch: claude/fervent-fermi-4xpd0c
    base: main
    pr: 996
    advances:
      - {goal: ubiquitous-meaning-goal, criterion: AC2}
    checks:
      - tests/test_identifiers.py:
          - test_a_name_that_its_terms_identifier_gives_passes
          - test_a_public_name_that_differs_from_its_terms_identifier_is_an_error
          - test_the_spelling_and_case_of_a_term_stay_as_written
          - test_a_term_that_is_not_letters_digits_and_spaces_names_no_symbol
          - test_a_member_is_its_parents_identifier_a_dot_and_its_own_term
          - test_a_private_name_is_not_checked
          - test_words_that_no_approved_term_contains_make_one_summary_warning
          - test_a_symbol_whose_term_is_an_alias_is_reported_with_its_canonical_term
          - test_a_word_that_differs_from_an_approved_word_only_in_case_is_approved
          - test_a_private_member_of_a_public_class_is_not_checked
          - test_a_member_follows_the_whole_term_of_a_parent_with_several_words
          - test_a_canonical_term_is_not_reported_as_an_alias
          - test_this_repository_has_no_name_that_differs_from_its_term
---

# Identifier vocabulary

Build [decision 0014](../decisions/0014-identifier-vocabulary.md), which derives each public
identifier from its term. The decision left the codes and the name of the check to its
implementation.

- `identifier-check`: `ubiq check` reports E025 for a public symbol whose name differs from the
  identifier its record's `term` gives, one W033 summary of the words that no glossary term
  contains, and W034 for a record whose term is an alias. It reads the order of the words and the
  part of speech of none of them, and it adds no `approved` field, which
  [#68](https://github.com/Ltilak13/ubiq/issues/68) decides.
