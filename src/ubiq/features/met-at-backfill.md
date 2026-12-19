---
name: met-at-backfill
status: shipped
requires: [criterion-scenarios, github-sync]
codes: []
config: []
docs: docs/github-sync.md
summary: Record "met at" on the issue of a met criterion that GitHub closed before the sync could.
issue: 190
priority: P2
pr: 191
checks:
  - tests/test_sync.py::test_an_issue_closed_before_the_sync_gets_its_met_at_comment_once
  - tests/test_sync.py::test_proof_comments_are_paginated_and_only_bot_comments_count
  - tests/test_sync.py::test_commit_messages_and_branch_names_name_issues
  - tests/test_sync.py::test_refs_mark_an_issue_in_review_without_a_closing_keyword
  - tests/test_sync.py::test_a_closing_keyword_on_an_unmet_criterions_own_issue_warns
edits:
  - test: tests/test_sync.py::test_an_issue_closed_before_the_sync_gets_its_met_at_comment_once
    why: "Decision 0040 moves the module this test reads into `ubiq.tracking`; only the import or path changed."
  - test: tests/test_sync.py::test_commit_messages_and_branch_names_name_issues
    why: "Decision 0040 moves the module this test reads into `ubiq.tracking`; only the import or path changed."
---

Tracked by #190. The sync posts the comment once for an issue that closed first, and finds
implementing pull requests from `Refs #n` and branch names. The issue stays open until the
comments on the affected criterion issues exist.
