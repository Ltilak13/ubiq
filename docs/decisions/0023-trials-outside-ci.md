---
name: trials-outside-ci
question: 76
status: proposed
accept_on_merge: true
decided: 2026-12-12
by: Claude proposed it in a Claude Code session for Lucas to review
built: false
options: [run trials in CI with model credentials, run trials inside ubiq check, run trials outside CI and check their recorded results, treat a trial as a review]
outcome:
  - A trial is evidence that an agent produces. An agent with a stated persona uses one of ubiq's skills on a repository it has not seen, and a deterministic grader decides each run's outcome.
  - Trials run outside CI. No CI job, `ubiq check`, or `ubiq sync` starts an agent, calls a model, or needs model credentials.
  - The run commits its result. The result names the commit it ran at, the digest of each input, and each run's output and verdict.
  - CI and `ubiq check` read the recorded result as they read scenario results. They check that it exists, that its inputs are unchanged, and that grading each recorded output again gives the recorded verdict.
  - A stale or missing result proves nothing. The criterion is then not met.
  - The runner is a script in this repository that calls an agent command the operator names. The ubiq package holds the result format, the freshness check, and the graders, and it adds no agent or model dependency.
closes: false
---

# Run trials outside CI and check their results

Some goal criteria ask whether a person or an agent can use ubiq. Neither a
test nor a scenario can decide that, and a review records an opinion. A
trial answers with an outcome: an agent with a stated persona uses one of
ubiq's skills on a repository it has not seen, and a grader checks what it
produced. The agent's run is not deterministic, and it needs a model. This
decision keeps the run out of CI and puts only its recorded result in CI.

## Where a trial sits

A trial has the parts of two kinds of proof that ubiq already accepts.

| Proof | Produced | Decided by | Recorded |
| --- | --- | --- | --- |
| Cited test or scenario | In CI, on each run | Pytest or pytest-bdd | Results file passed to the sync |
| Review | Outside CI, by a person | The reviewer's judgment | `review` with the commit in `at` |
| Trial | Outside CI, by an agent | A deterministic grader | Committed result with the commit and input digests |

A trial is produced like a review: outside CI, at a named commit. It is
decided like a test: a grader compares the output with a key, or runs
`ubiq check` on a record that the agent wrote. It doesn't record a judgment.

## The no-code specs goal

The [no-code specs goal](../goals/no-code-spec-goal.md) says that every check
runs in CI with no agent. Under this decision that still holds. The check of a
trial is the check of its recorded result: the result exists, its input
digests match the files, and the graders give the same verdicts on the
recorded outputs. That check reads files and runs no agent. The trial is
evidence for a check, as a review is, and not a check.

A clean checkout can confirm every trial result with no model credentials.
It cannot produce a new result. When a pull request changes a trial's input,
the result goes stale, and an agent session runs the trial again in that pull
request or a later one.

## The composable knowledge goal

The [composable knowledge goal](../goals/composable-knowledge-goal.md) says
that ubiq stays deterministic. The output of `ubiq check` and `ubiq sync`
depends only on the files in the checkout and the results passed to them.
No ubiq command starts an agent. The runner is a repository script, as
`scripts/run_sync_scenarios.py` is, and the agent it calls is an external
command.

Grading the recorded outputs again keeps the check deterministic and catches
a result whose verdicts don't follow from its outputs. It doesn't make the
agent's run repeatable. A trial runs several times and passes when enough of
those runs pass. The trial record sets the count and the threshold, and the
pull request that sets them is where they get reviewed.

## Options not taken

- **Run trials in CI with model credentials.** Every pull request would need a
  model service, its cost, and its availability. A run could pass and then fail
  with no change to the repository. This breaks the no-code specs goal.
- **Run trials inside `ubiq check`.** This breaks both goals: the check would
  call a model and its output would vary from run to run.
- **Treat a trial as a review.** A review fits a criterion that needs
  judgment. A trial's outcome is decided by a grader, so it can be checked
  again and can go stale when its inputs change. A review can't.

## What stays

Criteria that need judgment keep a recorded review, such as AC1 and AC2 of the
[domain model goal](../goals/domain-schema-goal.md). The trials plan sequences
the work and starts with AC4 and AC6 of that goal. Accepting this decision
schedules no work.
