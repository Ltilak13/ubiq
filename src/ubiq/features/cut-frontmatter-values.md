---
name: cut-frontmatter-values
requires: [frontmatter-schemas]
codes: [W033]
config: []
docs: docs/spec.md#cut-frontmatter-values
summary: Report a frontmatter value that YAML cuts short where a hash follows a space and text, which it reads as a comment.
checks:
  - tests/test_frontmatter_comment_check.py:
      - test_a_value_cut_by_a_hash_and_a_word_is_reported_at_its_line
      - test_a_real_comment_a_quoted_value_and_a_hash_inside_a_word_are_not_reported
      - test_text_outside_the_frontmatter_and_files_without_it_are_not_read
      - test_check_reports_w033_in_a_repository
      - test_no_record_in_this_repository_has_a_value_that_a_comment_cuts
---

`ubiq check` reports W033 when a frontmatter plain scalar is followed by whitespace, `#`, and a
character other than a space, as in `gap: merged (PR #60) and more`. YAML parses that as
`merged (PR` and reads the rest as a comment, so the record loses text without a diagnostic.
A comment with a space after the `#`, a quoted scalar, and a block scalar are not reported.
