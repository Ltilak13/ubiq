---
name: step-claim
status: shipped
requires: [plan-records, github-sync]
codes: []
config: []
docs: docs/github-sync.md#claiming-a-step
summary: Claim a ready plan step by creating the branch claim/PLAN/STEP, which GitHub creates for one caller only.
checks:
  - tests/test_claim.py:
      - test_a_ready_step_is_claimed_by_a_branch_that_starts_with_one_empty_commit
      - test_a_claim_that_exists_fails_and_names_the_holder
---

`ubiq claim PLAN STEP` makes the claim that
[decision 0034](../../../docs/decisions/0034-atomic-step-claim.md) describes, so two agents
cannot both start one step.
