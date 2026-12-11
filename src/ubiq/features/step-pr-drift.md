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
  - tests/test_pr_evidence.py::test_a_landed_step_branch_is_spent_so_later_pull_requests_from_it_are_not_drift
  - tests/test_pr_evidence.py::test_a_pull_request_opened_before_the_step_landed_is_still_drift
---

Planned in #184. A plan step records its pull request in `pr` by hand, and merged steps have
drifted. The sync reads pull requests by head branch for each step that names a `branch`.
