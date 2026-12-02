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
checks:
  - tests/test_pr_evidence.py::test_unlisted_pull_request_on_a_step_branch_is_drift_and_listed_is_not
  - tests/test_pr_evidence.py::test_open_pull_request_on_a_step_branch_counts_too
---

Planned in #184. A plan step records its pull request in `pr` by hand, and merged steps have
drifted. The sync reads pull requests by head branch for each step that names a `branch`.
