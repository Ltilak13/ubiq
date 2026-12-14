---
name: sync-opens-plan-issues
question: 460
status: proposed
decided: 2026-12-14
by: Claude proposed it in a Claude Code session for Lucas to review
options: [the sync opens the issue of an active plan that names none, a person opens each plan's issue, a new plan borrows the issue of another record, a plan has no issue and its steps no parent]
outcome:
  - "A plan's `issue` is optional. An active plan that names none gets an issue that the sync opens, with the marker `ubiq-plan: <plan>`, as it opens a step's or a criterion's."
  - A proposed, done, or abandoned plan that names no issue gets none. A plan that names its issue keeps it.
  - The steps of an active plan with no `issue` become sub-issues of the issue that carries the plan's marker. Until that issue exists, their links wait, and the run that opens it reports the wait as pending.
  - '`ubiq sync github --record-prs` writes the number of the opened issue into the plan as `issue`, as it does for a step.'
  - The plan marker has one word after `ubiq-plan:`, and a step marker has two, so neither is read as the other.
closes: false
---

# The sync opens a plan's issue

A plan must name its `issue`, and the sync never opens one. The owner doesn't
write issues by hand, so a new plan borrows the issue of another record: plan
`fewer-commands` names #460, the issue of plan `simplification-2`, and plan
`decision-queue` names #118, the issue of the work tracking goal. When such a
plan becomes active, the sync makes its steps sub-issues of the borrowed
issue, under the wrong parent. This decision lets the sync open the issue, as
it already does for a step and a criterion.

## How it works

The sync already opens an issue for a step or a criterion that names none. It
writes a marker into the body, finds the issue again by that marker, and
`--record-prs` writes the number back into the step once the step lands. A
plan gets the same mechanism:

| Record | Marker | Opened when |
| --- | --- | --- |
| Criterion | `ubiq-goal: <goal> <criterion>` | The criterion is open and has no issue |
| Plan step | `ubiq-plan: <plan> <step>` | The plan is active and the step has no `issue` and no `pr` |
| Plan | `ubiq-plan: <plan>` | The plan is active and has no `issue` |

A step's sub-issue link needs the number of its plan's issue. When the plan
names none, the sync finds it by the plan's marker. The run that opens the
plan's issue also opens the steps' issues, and those can't be linked yet, so
the link waits for the next run. That run reports nothing as drift, as a
`requires` link to a step whose issue the same run opens already does.

Only an active plan gets an issue. A proposed plan mirrors no steps, so it
needs no parent. Its issue opens when it becomes active.

## Options not taken

- **A person opens each plan's issue.** The owner decided not to write issues
  by hand. An agent can't either: the repository's hook blocks issue writes,
  so that every issue is a view of a record.
- **A new plan borrows the issue of another record.** This is what happens now.
  The steps become sub-issues of an issue that tracks other work, and a `done`
  plan would close or comment on that issue.
- **A plan has no issue and its steps no parent.** The steps would still be
  tracked, but nothing would group them on GitHub, and the plan's priority and
  `done` comment would have no issue to go on.

## Decision questions

Step `question-issues` of the [decision queue plan](../plans/decision-queue.md)
plans the same mechanism for a decision: the sync opens the `question` issue
of a proposed decision that names none. That step and this decision share one
rule, so a record that the sync mirrors never needs an issue that a person
wrote. This decision covers plans only. When `question-issues` starts, it can
reuse the marker lookup and the write-back from this change, and it answers
the question that the plan's section "The plan's own issue" asks.

## After this lands

Plan `fewer-commands` is active, so its step issues are sub-issues of #460,
the issue of plan `simplification-2`. A layer of this change drops its
borrowed `issue`, and the sync then opens its own issue and moves the step
issues under it. Plan `decision-queue` is proposed, so it mirrors no steps
under #118 yet. It drops its borrowed `issue` in the pull request that makes
it active.
