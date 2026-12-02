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
review:
  by: Claude agent (automated review; no human has confirmed it)
  note: "PR #191 gives a met criterion's issue that closed before the sync one 'met at' comment, reading only the bot's comments; counts `Refs #n` and `issue-<n>` branches as implementing pull requests; and warns, failing `--check`, when a pull request closes an unmet criterion's own issue by keyword. tests/test_sync.py covers the backfill, the evidence, and the warning. The named criterion issues got their comments on main (#79 has 'composable-knowledge-goal AC1 is met at 4af1d5e'). CI passes on main."
  at: aa1213bc38f6113aea0ad35bf345935b3652a13f
  date: '2026-12-01'
---

Tracked by #190. The sync posts the comment once for an issue that closed first, and finds
implementing pull requests from `Refs #n` and branch names. The issue stays open until the
comments on the affected criterion issues exist.
