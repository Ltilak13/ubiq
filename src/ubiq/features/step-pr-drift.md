---
name: step-pr-drift
status: shipped
requires: [plan-records, github-sync]
codes: []
config: []
docs: docs/github-sync.md
summary: Report plan steps whose branch has a pull request that the step does not list.
issue: 184
priority: P2
review:
  by: Claude Code agent (automated review; no human has confirmed it)
  note: "PR #260 landed `step-pr`: for each plan step with a `branch`, an open or recently closed pull request from that branch that the step's `pr` does not list is drift (tests/test_pr_evidence.py passes on main). No scenario file yet, so this uses the review route."
  at: 6dca28878d1b1d99da88862fc9a0942d913a1aba
  date: '2026-11-30'
---

Planned in #184. A plan step records its pull request in `pr` by hand, and merged steps have
drifted. The sync reads pull requests by head branch for each step that names a `branch`.
