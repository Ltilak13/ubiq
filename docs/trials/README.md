# Trials

A trial is evidence that an agent produces. An agent with a persona uses one of
ubiq's skills on a fixture repository it has not seen, and a deterministic grader
decides each run from what the agent produced. It runs outside CI, as
[decision 0023](../decisions/0023-trials-outside-ci.md) says, and CI reads only its
recorded result. The [trials plan](../plans/trials.md) sequences the work.

A trial is one record in this folder. It names the goal criterion it proves, the
persona, the skill, the fixture, the tasks, the grader, the number of runs, and how
many must pass. The criterion names the trial back in its `trial` field, next to
`scenario: true` and `checks:`, and stores no `assessment`, `support`, `gap`, or
`review`. A persona is one record in `docs/personas/` that states what the agent may
read and run; the body of the record is the role that the runner gives the agent.

`ubiq check` reports E006 for a trial that names a missing criterion, persona, skill,
or goal, and for a criterion that names a missing trial. It reports E022 for a trial
that names a fixture or answer key the repository lacks, a persona that reads a file
the repository lacks, a trial that needs more passing runs than it makes, and a
criterion whose trial proves another criterion
([diagnostics](../spec.md#diagnostics)).

## Results

An agent runs a trial outside CI and commits `NAME.result.json` beside the trial
record ([trial_results.py](../../src/ubiq/trial_results.py) documents the format). It
holds the commit the trial ran at, the agent command and model, one digest for each
input, and each run's output, verdict, and transcript (the digest and size of what the
agent command wrote to its standard output and error). The inputs are the trial record, the
persona, the skill's files, the fixture, the answer key if the grader has one, and
the docs the persona may read. A result is fresh while every digest equals the
digest of its input now.

`ubiq check` reads only the result file and never starts an agent:

- E023 for a criterion that names a trial with no result, a result that cannot
  be read or has a run with no transcript, a result whose commit is not an ancestor
  of the checked commit, a result that does not record each task as many times as the
  trial runs it, and a fresh result whose recorded verdict differs from grading its
  output again. A directory that is not the top of a git repository, and a shallow
  clone that lacks the commit, cannot be compared, so the commit check reports nothing
  there.
- W029 for a stale result, naming the inputs that changed. A stale result decides
  nothing, and grading it again would compare it with different inputs, so the
  check does not grade it.

These two checks show that a result has the shape a run leaves and was made at a commit
that exists in the history. They do not show that an agent ran: a digest is something a
person can write, and no transcript is kept beside it. A reviewer who wants more reads the
agent command and model the result names, and runs the trial again. Squash and rebase
merges rewrite the commit a result names, so merge the layers of a stack with merge
commits ([stacks](../agents/stacks.md#merge-a-stack)). A result left naming a commit that a
squash or rebase merge removed fails E023 on `main`, and an agent session runs the trial again.

A task passes when at least `pass` of its runs pass, and a trial passes when every
task passes. A task can `seed` files that the runner writes into the copy before the
agent starts, and `expects` file patterns that each must match a file the run wrote. The `check` grader writes the seed and then the run's files into a copy of
the fixture and passes it when `ubiq check` reports no schema error there. A run that wrote
no file, or none for an `expects` pattern, fails. The `key` grader passes a
run whose answers equal the key's, after stripping and case-folding text, for at least
`rate` of the key's questions. The key is JSON, `{"answers": {question: answer}}`.

## Run a trial

An agent session runs a trial with [run_trial.py](../../scripts/run_trial.py) and commits the
result it writes:

```sh
python scripts/run_trial.py schema-form --agent "COMMAND" --model MODEL
```

`COMMAND` is the agent, which the operator names: it reads the prompt on standard input,
works in its current directory, and exits. For each run of each task the runner copies the fixture
to a fresh directory outside the checkout, with no git history, installs ubiq in a virtual
environment there, runs the command in the copy, grades what the agent left, and writes the result.
The command finds the persona, the skill, the task, and the docs the persona may read in the
variables that the script documents. The ubiq package has no agent or model dependency, and no CI job
runs the script. Its exit status is 0 for a passing trial, 1 for a failing one, and 2 when it could
not run.

## Trial fields

<!-- ubiq:schema-table schema=.ubiq/schemas/trial.yaml -->
| Field | Type | Required | Expected values | Description | Links to |
| --- | --- | --- | --- | --- | --- |
| `fixture` | string | yes | pattern `\S` | The repository path of the directory that the runner copies for each run. The agent has not seen it. | |
| `grader` | object | yes | | Deterministic code that decides one run from its output. `check` runs `ubiq check` on the files the agent wrote and passes a run with no schema error. `key` compares the agent's answers with the answer key at `key` and passes a run whose answers match at a rate of at least `rate`. | |
| `name` | string | yes | pattern `^[a-z0-9]+(-[a-z0-9]+)*$` | Stable identifier, matching the file name. | |
| `pass` | integer | yes | | How many of the runs of each task must pass for the trial to pass. | |
| `persona` | string | yes | pattern `^[a-z0-9]+(-[a-z0-9]+)*$` | The persona record whose limits the agent works under. | `persona` to persona |
| `proves` | object | yes | | The goal criterion that the trial proves. The criterion names the trial back in its own `trial` field. | `proves` to goal |
| `runs` | integer | yes | | How many times the runner runs each task. | |
| `skill` | string | yes | pattern `^[a-z0-9]+(-[a-z0-9]+)*$` | The ubiq skill that the agent uses. | `exercises` to skill |
| `tasks` | array of object | yes | | What the agent is asked to do, one task per entry, each in its own run. | |
<!-- /ubiq:schema-table -->

## Persona fields

<!-- ubiq:schema-table schema=.ubiq/schemas/persona.yaml -->
| Field | Type | Required | Expected values | Description | Links to |
| --- | --- | --- | --- | --- | --- |
| `commands` | array of string | yes | items: pattern `\S` | The commands the agent may run, by name. The runner offers nothing else. | |
| `name` | string | yes | pattern `^[a-z0-9]+(-[a-z0-9]+)*$` | Stable identifier, matching the file name. | |
| `reads` | array of string | yes | items: pattern `\S` | Repository path patterns of the docs the agent may read. A result goes stale when one of these files changes. Each pattern must match a file. | |
<!-- /ubiq:schema-table -->
