---
name: derived-built
question: 577
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-20
by: "An agent proposed it for step derived-built-decision of plan derived-built, at the owner's request of 2026-12-20"
options: [keep `built` as a flag that a person sets, add an in-progress value that a person sets, derive the Built column from the plan steps that build the decision]
outcome:
  - "A plan step names the decision it tracks in `decides`. The step that a decision's `by` names while the decision is proposed keeps the link after the acceptance rewrites `by`."
  - "The steps that build a decision are the plan steps that `requires` a step that tracks it, directly or through other building steps. The decision-first stack already makes each building step require that step, so a building step needs no new field."
  - "A step that tracks another decision builds none, and the steps behind it build that other decision. A tracking step that cites tests or scenarios is also the work, so it builds the decision it tracks."
  - "A building step counts as built when it is `status: done`, or when it names a `pr` and sets no `remaining`. The list is generated without the test results, so it does not say that the step's tests pass. The sync and `ubiq next --results` say that."
  - "The Built column of an accepted decision is derived. It shows `yes` when every building step is built, `no` when none is, and `K of N` when K of the N building steps are built."
  - "`built: true` stays as the owner's statement for a decision that no plan step builds, and the column shows `yes` for it. A decision with no building step and no `built: true` shows `no`. No record sets an in-progress value by hand."
  - "`built` takes only the value `true`, and only on a decision that no plan step builds. For a decision that has building steps, the count is the answer, and `ubiq check` reports a `built` field on it."
---

# Derive the Built column from the plan steps that build a decision

The decision list shows `yes` or `no` in its Built column, from the `built` flag of each
record. A person or an agent sets the flag by hand. This record replaces the flag with a
count of plan steps where a plan builds the decision.

`question` is #577, the issue of step `decisions-log-state` of plan
[simplification-2](../plans/simplification-2.md), which asked the list to show whether a
decision is built. This record changes the answer to that question, so its comment goes
on the same issue.

## The question

`no` has two meanings in the list. It can mean that no work started, and it can mean that
three of five steps merged. When this record was proposed, the list showed `no` for 25
accepted decisions.
Decisions 0027 and 0031 were among the records with `built: false`, and the steps that
build them had merged. Nothing sets the flag when the work lands, so the flag goes stale.

The owner asked whether `built` needs an in-progress value. The state of the work is
already in the plans, so a value set by hand would be a second home for it.

## Options

- **Keep `built` as a flag that a person sets.** The list stays as it is. It cannot show
  work in progress, and it shows `no` for built work until someone edits the record.
- **Add an in-progress value that a person sets.** The list can show three states. Someone
  must now edit the record twice, when the work starts and when it ends, and nothing
  reports a record that nobody edited.
- **Derive the column from the plan steps.** This is the outcome. The plan steps already
  record which work depends on the decision and which pull request landed each step. The
  list reads them, so the column changes in the pull request that lands a step.

## How the list reads a decision

```yaml
steps:
  measure-check-decision:
    requires: []
    decides: measure-check
    pr: 973
    status: done
  measure-check-prototype:
    requires: [measure-check-decision]
    pr: 972
  compiler-loop-forms:
    requires: [measure-check-prototype]
```

Step `measure-check-decision` tracks decision `measure-check`. Step
`measure-check-prototype` requires it, and `compiler-loop-forms` requires the prototype, so
two steps build the decision. One of them names a pull request. The column shows `1 of 2`.

A step in another plan can require the decision's step with `plan/step`, and more than one
step can track one decision. The list counts each building step once.

The list stops at a step that tracks another decision. That step is a judgment and builds
nothing, and the steps that require it build its own decision. Some older steps hold the
decision and the work together: the step tracks the decision and cites the tests of the
work. Such a step counts as a building step of its decision.

## What the column does not say

The list is a file in the repository, and `ubiq check` compares it with the records
without the network and without test results. A step that names a `pr` on `main` has
landed, because the layer that does the work commits the field. The column does not say
that the cited tests of the step pass. The sync closes the step's issue when they pass, and
`ubiq next --results` reports a step that landed without proof.

A partial step names a `pr` and says what is missing in `remaining`
([decision 0044](0044-partial-steps.md)). It does not count as built.

## What `built` still does

Decisions 0001 to 0005, 0016, 0017, 0019, 0020 and 0026 are built, and no plan step builds
them. `built: true` stays for such a record. It is the owner's statement. A record sets it
once, so it does not go stale the way an in-progress value does.

The field has no other use:

- A record does not write `built: false`. A record without the field says the same, and the
  schema accepts only `true`.
- A decision that has building steps does not set `built`. If the flag could say `yes` while
  a building step is open, the list would again show a statement that nothing keeps current.
  Decision 0018 was such a record: it set `built: true`, and its one building step had not
  landed. `ubiq check` reports the field on such a decision, and the count is the answer.

When a plan first gives a building step to a decision that sets `built: true`, the check
reports the flag, and the same pull request removes it.

## Not decided here

- Whether the acceptance job and the decision gate read `decides` in place of the step
  name in `by` ([decision_pull.py](../../scripts/decision_pull.py)). They can, and the
  lookup then needs no prose pattern.
- Whether a goal criterion can build a decision. The
  [decision-queue plan](../plans/decision-queue.md) gives a criterion a `decision` field
  for the decision it waits on, and that step is not started.
