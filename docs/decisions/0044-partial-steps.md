---
name: partial-steps
question: 832
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-19
by: proposed in a Claude Code session on 2026-12-19, for step partial-steps of plan checked-evidence
built: false
options: [list only the pull request that finishes a step, split each part into its own step, mark each listed pull request as partial, mark the step partial with what remains]
outcome:
  - "A plan step can set `remaining`: text that says what part of the step its merged pull requests did not deliver. A step that sets it is partial."
  - "`remaining` requires `pr`, and it cannot be set with `checks`, `scenario`, `status`, or `review`. A route to proof closes the step's issue, and `remaining` says the step is not done, so a step has one or the other. The schema enforces both rules."
  - "The sync does not report `step-landed` for a partial step. The step's issue stays open, as for any unproved step."
  - "`ubiq check` does not report W017 for a partial step, as it does not for a step that has not started. A step with `pr` and neither `remaining` nor a route to proof still gets W017."
  - "The pull request that finishes the step adds its number to `pr`, adds the route to proof, and removes `remaining`, in one commit. The schema rejects a step that keeps `remaining` next to its new `checks`."
  - "Step `claim-model` of plan `checked-evidence` lists pull request 838 in `pr` again and sets `remaining`."
---

# Mark a plan step that landed in part

## The question

A step's `pr` records the pull requests that delivered its work
([plan behavior](../github-sync.md#plan-behavior)). When one of them merges into the plan's
trunk and the step is not proved, the sync reports `step-landed`, and the `apply` and `drift`
jobs fail. That is right when a pull request merged without the proof it should have cited.
It is wrong when the step is meant to land in parts.

Step `claim-model` lands one strict claim rule per pull request.
[Pull request 838](https://github.com/Ltilak13/ubiq/pull/838) landed the second rule and listed
itself in `pr`, and every sync of `main` failed after it merged. The step can cite no tests
yet: once they passed, its issue would close before the other rules hold.
[Pull request 955](https://github.com/Ltilak13/ubiq/pull/955) made `main` green by removing
`pr: [838]`, so the record no longer says that any of the step's work merged.

## Options

- **List only the pull request that finishes a step.** This is what pull request 955 did. The record
  stays quiet, but it loses the fact that part of the work merged, and a reader of the plan
  sees an unstarted step. `ubiq next` can then offer it as free work.
- **Split each part into its own step.** Each part gets its own proof and its own issue. The
  tests of a part that has already merged pass on the base, so
  [cited_checks_fail_on_base.py](../../scripts/cited_checks_fail_on_base.py) rejects a new step
  that cites them, and a step whose parts are rules of one model would be split into steps that
  no single test proves.
- **Mark each listed pull request as partial.** `pr: [{number: 838, part: "rule 2"}]` says
  what each pull request did, but it changes the type of `pr`, and every reader of the field
  and every record that lists a pull request would have to change.
- **Mark the step partial with what remains.** This is the outcome. One new field, read by
  two checks, and `pr` keeps its type.

## What changes

```yaml
claim-model:
  requires: [cited-formal-exists]
  issue: 832
  pr: [838]
  remaining: "Strict claim rules 1, 3, and 4, and the TLA+ model whose invariants the step cites."
```

- The plan schema adds `remaining` to a step, requires `pr` with it, and rejects it next to
  `checks`, `scenario`, `status`, or `review`.
- `_fact_step_landed` in [sync.py](../../src/ubiq/tracking/sync.py) skips a step that sets
  `remaining`.
- W017 in [proof.py](../../src/ubiq/proof.py) skips a step that sets `remaining`.
- [GitHub sync](../github-sync.md) says what a partial step is and what the finishing pull
  request changes.

## What this does not settle

- **How long a step stays partial.** Nothing reports a step that keeps `remaining` for
  months. The text says what is left, and `ubiq next` can show it later if that helps.
- **`record-prs`.** It still writes `pr` only for a step that names none. A partial step names
  one, so the pull request that finishes it adds its own number, as the outcome says.
