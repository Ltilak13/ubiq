---
symbols:
  cmd_claim:
    id: symbol:ubiq.tracking.claim.cmd_claim
    feature: step-claim
    term: cmd claim
    scenarios: [tests/test_claim.py::test_a_ready_step_is_claimed_by_a_branch_that_starts_with_one_empty_commit]
    params:
      type: object
      additionalProperties: false
      properties:
        args: {"x-python-kind": "positional-or-keyword"}
        transport: {"x-python-kind": "positional-or-keyword", "x-python-type": "Transport", "x-python-default": "urllib_transport"}
      required: ["args"]
    result: {"type": "integer", "x-python-type": "int"}
    errors: false
---

# claim.py

## `cmd_claim`

Claim a ready plan step by creating the branch `claim/PLAN/STEP`, which starts with one empty commit on the plan's trunk that names the step and the session. It exits 0 when it claimed the step, 1 when the step is not free or the branch exists (naming the holder), and 2 when it could not try.
