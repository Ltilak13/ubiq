---
name: scope-review
requires: [glossary, overlap]
codes: []
config: [candidate_shapes, candidate_except]
docs: docs/guide.md#review-a-candidates-scope
summary: A read-only report that joins each candidate term with its owners, similar terms, and overlapping text, from `ubiq terms --candidates --scope`.
checks:
  - tests/test_scope_review.py::test_each_candidate_lists_uses_owners_and_the_repeated_text
  - tests/test_scope_review.py::test_missing_evidence_is_marked_unavailable_with_a_reason
  - tests/test_scope_review.py::test_a_candidate_names_the_defined_terms_it_resembles
  - tests/test_scope_review.py::test_the_report_is_identical_on_every_run_and_needs_no_credentials
  - tests/test_scope_review.py::test_discovery_advises_and_a_broken_declaration_fails_the_check
---

The report advises and never writes. It lists where each candidate is used and who owns
the file, which defined terms it resembles, and which near-duplicate paragraphs mention
it, so a reviewer can tell a new term from a shared rule or incidental wording before
promoting anything. The repository runs it in CI.
