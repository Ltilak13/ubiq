---
name: trials
status: active
priority: P3
steps:
  trials-decision:
    decides: trials-outside-ci
    requires: []
    branch: claude/brave-fermi-w3v31i-trials-trials-decision
    pr: 796
    status: done
    review:
      by: Ltilak13
      note: Decision 0023 is accepted as proposed. The owner merged pull request 756, which set its status to accepted.
      at: 1f8e44fc64d8c6f9bac33ece19d113126b8f0780
      date: 2026-12-15
      untestable: Accepting a decision is a judgment; no executable test can decide it.
  trial-records:
    requires: [trials-decision]
    branch: claude/brave-fermi-w3v31i-trials-trial-records
    pr: 795
    base: claude/brave-fermi-w3v31i-trials-trials-decision
    checks:
      - tests/test_trials.py:
          - test_a_consistent_trial_and_criterion_report_nothing
          - test_a_trial_that_proves_a_missing_criterion_is_e006
          - test_a_criterion_that_names_a_missing_trial_is_e006
          - test_a_trial_that_names_a_missing_persona_or_skill_is_e006
          - test_a_missing_fixture_or_answer_key_is_e022
          - test_a_criterion_with_a_trial_stores_no_assessment
  trial-results:
    requires: [trial-records]
    branch: claude/brave-fermi-w3v31i-trials-trial-results
    pr: 794
    base: claude/brave-fermi-w3v31i-trials-trial-records
    checks:
      - tests/test_trial_results.py:
          - test_a_criterion_whose_trial_has_no_result_is_e023
          - test_a_fresh_result_with_matching_verdicts_reports_nothing
          - test_a_recorded_verdict_that_grading_does_not_give_is_e023
          - test_a_changed_input_makes_the_result_stale_and_decides_nothing
          - test_every_kind_of_input_changes_a_digest
    edits:
      - test: tests/test_trial_results.py::test_a_fresh_result_with_matching_verdicts_reports_nothing
        why: "outcomes no longer takes a schema check (trial-sync), so the call drops schema_clean; assertions unchanged"
      - test: tests/test_trial_results.py::test_a_recorded_verdict_that_grading_does_not_give_is_e023
        why: "outcomes now reads recorded verdicts only (trial-sync), so a verdict that grading contradicts counts as passed there; E023 still reports it, and that failing check is what stops the result from merging"
      - test: tests/test_trial_results.py::test_a_changed_input_makes_the_result_stale_and_decides_nothing
        why: "outcomes no longer takes a schema check (trial-sync), so the call drops schema_clean; assertions unchanged"
    advances:
      - goal: checkable-contracts-evidence-goal
        criterion: AC3
      - goal: checkable-contracts-evidence-goal
        criterion: AC4
  trial-runner:
    requires: [trial-results]
    branch: claude/brave-fermi-w3v31i-trials-trial-runner
    pr: 793
    base: claude/brave-fermi-w3v31i-trials-trial-results
    checks:
      - tests/test_run_trial.py:
          - test_a_passing_trial_writes_a_result_that_ubiq_check_accepts
          - test_each_run_works_in_a_fresh_copy_of_the_fixture_outside_the_checkout
          - test_a_failing_trial_still_writes_its_result_and_exits_1
          - test_a_key_trial_reads_the_answers_the_agent_writes
          - test_a_scratch_directory_inside_the_checkout_is_refused
  trial-sync:
    requires: [trial-results]
    branch: claude/brave-fermi-w3v31i-trials-trial-sync
    pr: 792
    base: claude/brave-fermi-w3v31i-trials-trial-runner
    checks:
      - tests/test_trial_sync.py:
          - test_a_fresh_passing_result_closes_the_criterions_issue_with_the_commit
          - test_a_missing_or_stale_result_leaves_the_issue_open
          - test_a_fresh_failing_result_after_the_issue_closed_opens_a_regression
          - test_ubiq_next_says_which_criterion_needs_a_run_of_its_trial
  schema-form-trial:
    requires: [trial-runner, trial-sync]
    branch: claude/brave-fermi-w3v31i-trials-schema-form-trial
    pr: 791
    base: claude/brave-fermi-w3v31i-trials-trial-sync
    advances:
      - goal: domain-schema-goal
        criterion: AC4
  frontmatter-query-decision:
    decides: frontmatter-query-fixture
    requires: []
    branch: claude/brave-fermi-w3v31i-trials-frontmatter-query-trial-decision
    base: claude/brave-fermi-w3v31i-trials-schema-form-trial
    pr: 812
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision frontmatter-query-fixture by merging pull request 812."
      at: 88ced861a5c23e8b3561480ead9bb8d01a472970
      date: 2026-12-21
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  frontmatter-query-trial:
    requires: [trial-runner, trial-sync, frontmatter-query-decision]
    branch: claude/brave-fermi-w3v31i-trials-frontmatter-query-trial-prototype
    base: claude/brave-fermi-w3v31i-trials-frontmatter-query-trial-decision
    pr: 811
    checks:
      - tests/test_frontmatter_query.py:
          - test_a_frontmatter_file_is_one_record_with_its_name_as_id_and_no_body
          - test_an_entry_without_records_is_not_a_query_input
          - test_the_fixture_answers_as_a_record_per_skill
          - test_every_answer_of_the_key_follows_from_the_fixtures_frontmatter
          - test_a_run_passes_at_eight_right_answers_and_fails_at_seven
    advances:
      - goal: domain-schema-goal
        criterion: AC6
  step-trial-path-removed:
    requires: [trial-sync]
    branch: claude/brave-fermi-w3v31i-trials-w019-test
    base: claude/brave-fermi-w3v31i-trials-frontmatter-query-trial-prototype
    pr: 819
    checks:
      - tests/test_trial_sync.py:
          - test_w019_does_not_count_a_step_as_landed_by_a_trial_result
  trial-provenance-check:
    requires: [trial-results]
    branch: claude/brave-fermi-w3v31i-trials-provenance-check
    base: claude/brave-fermi-w3v31i-trials-w019-test
    pr: 818
    checks:
      - tests/test_trial_results.py:
          - test_a_result_at_a_commit_that_is_not_an_ancestor_is_e023_and_decides_nothing
          - test_a_result_at_a_commit_the_repository_lacks_is_e023
          - test_a_run_without_a_transcript_makes_the_result_unreadable
      - tests/test_run_trial.py:
          - test_each_run_records_the_digest_and_size_of_the_agents_transcript
---

# Plan: trials

A goal criterion has two kinds of executable proof today: tagged scenarios
(`scenario: true`) and cited tests (`checks:`). This plan adds a third, the
trial. A trial is an agent with a stated persona that uses one of ubiq's own
skills ([apply-ubiq](../../skills/apply-ubiq/SKILL.md),
[compose-ubiq](../../skills/compose-ubiq/SKILL.md),
[maintain-ubiq](../../skills/maintain-ubiq/SKILL.md), or
[track-work](../../skills/track-work/SKILL.md)) on a repository it has not
seen, such as the [skills fixture](../../tests/fixtures/mattpocock-skills/ubiq.yaml).
A grader checks what the agent produced, not what it thinks: a record that it
writes passes validation, or its answers match a key, across several runs.

The plan serves the [contracts and evidence goal](../goals/checkable-contracts-evidence-goal.md):
a trial result names its claim, inputs, provenance, and the conditions under
which it goes stale. Its first trials prove AC4 and AC6 of the
[domain model goal](../goals/domain-schema-goal.md). Criteria that need
judgment, such as AC1 and AC2 of that goal, keep a recorded review.

The plan is `active`, and it names no `issue`, so the sync opens its issue
([the sync opens a plan's issue](../decisions/0026-sync-opens-plan-issues.md)) and
`--record-prs` writes the number back. It borrows no other record's issue. A step
gets `checks:` in the pull request that starts its work, following
[adding work](../agents/add-work.md). See [plan behavior](../github-sync.md#plan-behavior)
for how each step syncs.

## How a trial works

[Decision 0023](../decisions/0023-trials-outside-ci.md), "Run trials outside CI and
check their results" (the `trials-decision` step), sets the boundary. An agent runs the trial
outside CI and commits the result. CI and `ubiq check` read only the recorded
result, the way the sync reads scenario results today, so no check needs an
agent or a model.

| Part | What it holds |
| --- | --- |
| Trial record | The criterion it proves, the persona, the skill, the fixture, the task, the grader, the number of runs, and how many must pass |
| Persona | What the agent may see and use. For example, a new adopter sees only ubiq's installed docs and the `ubiq` command |
| Grader | Deterministic code that decides one run from its output: `ubiq check` on a record the agent wrote, or a comparison with an answer key |
| Result | The commit the trial ran at, the digest of each input, the agent command and model, and each run's output and verdict |

A criterion proved by a trial names it, next to `scenario: true` and `checks:`,
and stores no `assessment`, `support`, `gap`, or `review`. A criterion can
declare more than one kind of proof, and then each must pass.

## Steps

- `trials-decision`: accept decision 0023 or replace it. The owner accepted it
  by merging pull request 756, and this step records that
  ([propose and accept a decision](../decisions/README.md#propose-and-accept-a-decision)).
  The other steps start after it.
- `trial-records`: add the trial and persona record kinds and their schemas,
  and the criterion field that names a trial, through the
  [schema change workflow](../schema-workflow.md). `ubiq check` fails on a
  trial that names a missing criterion, persona, skill, fixture, or grader,
  and on a criterion that names a missing trial. The step also adds the first
  persona and the `schema-form` trial record, because a schema binding must
  select a file; [trials](../trials/README.md) describes the records.
- `trial-results`: define the committed result file and its freshness rule.
  A result is fresh while every input it names has the digest it recorded: the
  trial record, the persona, the skill's files, the fixture, the answer key, and
  the docs the persona may read. `ubiq check` reports a criterion whose trial
  has no result as an error, as E016 does for a scenario criterion with no
  scenario. It reports a stale result as a warning, and grades each recorded
  output again and fails when a verdict differs from the recorded one. The new
  codes take the next free numbers when the step lands.
- `trial-runner`: add [run_trial.py](../../scripts/run_trial.py), a script that runs a trial outside CI.
  It copies the fixture to a fresh directory outside the checkout with no git
  history, installs ubiq there, gives the agent the persona, the skill, and the
  task, runs it the declared number of times, grades each run, and writes the
  result. The agent is an external command that the operator names, so the ubiq
  package gains no agent or model dependency.
- `trial-sync`: `ubiq sync github` treats a trial criterion as met when its
  result is fresh and passes, and closes the criterion's issues with a comment
  that names the commit. A stale or missing result leaves it open. A fresh
  failing result after the issues closed opens a `Regression:` issue, as a
  failing scenario does. `ubiq next` and the needs-attention report list a
  criterion whose trial result is missing or stale.
- `schema-form-trial`: run the [schema-form trial](../trials/schema-form.md) to
  prove domain model AC4, that a record author can use schema descriptions and
  constraints as a form, with actionable field-level errors. A new adopter uses track-work on the skills fixture with one of
  ubiq's record schemas bound. One task writes a new record from the schema
  alone. Another starts from a record with field errors and fixes it from
  `ubiq check` output alone. A run passes when the record passes `ubiq check`
  with no schema error. The step sets AC4 to the trial in the same pull
  request. The trial is ready to run once the fixture binds its skill records
  to a schema and a task can seed a starting file; the step is proved when an
  agent session has run it with `scripts/run_trial.py` and committed the
  result, which needs an agent command that this plan does not name.
- `frontmatter-query-decision`: propose [decision 0036](../decisions/0036-frontmatter-query-fixture.md),
  which settles how `ubiq query` reads frontmatter, the answer key, and the rate for the step below. The owner accepts
  it by merging its pull request ([propose and accept a decision](../decisions/README.md#propose-and-accept-a-decision)).
- `frontmatter-query-trial`: run the [frontmatter-query trial](../trials/frontmatter-query.md) to prove domain
  model AC6, that representative queries answer most agreed facts about each file from frontmatter. A new
  adopter answers questions about the fixture's records with `ubiq query` and may not read the Markdown
  bodies. A run passes when its answers match the key at the rate that the trial record sets. The
  [decision 0036](../decisions/0036-frontmatter-query-fixture.md) settles the query model, the key, and the
  rate: a frontmatter-bound file is a query record, the key holds ten questions, and the rate is 0.8. The
  prototype adds the trial and the query support. The step sets AC6 to the trial in the pull request that
  commits the result of a run, which needs an agent command that this plan does not name.
- `step-trial-path-removed`: remove the step side of trial results from W019.
  Trials belong to goal criteria only, and the plan schema forbids `trial` on a
  plan step (E009), so `unrecorded_pr_diagnostics` in `src/ubiq/sync.py` no
  longer applies `with_trials` to the results it reads: a step's proof reads the
  results file alone. A test pins that a trial result does not count a step as
  landed, and another that a step naming a trial is rejected with E009.
- `trial-provenance-check`: check where a trial result came from. `ubiq check`
  today re-derives each verdict from the outputs the result records, and
  nothing verifies that the result's commit is in the repository's history or
  that its outputs came from an agent run, so a hand-written result can pass.
  Report a result whose commit is not an ancestor of the checked commit, and
  record enough of the run in the result, such as the agent command's own
  transcript digest, that a check can tell a run from a typed file. The step
  says in the pull request what the check can and cannot prove.

## Who does the work

Lucas reviews and merges pull requests and writes nothing by hand. An agent
session opens every pull request in this plan, runs each trial, and commits its
result. When a pull request changes a trial's input, `ubiq check` reports the
stale result, and the agent session working on that pull request runs the
trial again. The sync opens and closes the issues on `main`. No step waits on a
hand-written issue or comment.

## Step map

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=2aba8ad4d0ae -->
```mermaid
flowchart LR
  accTitle: Which trials steps wait on which?
  accDescr {
    trials has 10 steps.
    No prerequisites: frontmatter-query-decision and trials-decision.
    frontmatter-query-trial waits on frontmatter-query-decision, trial-runner and trial-sync.
    schema-form-trial waits on trial-runner and trial-sync.
    step-trial-path-removed waits on trial-sync.
    trial-provenance-check waits on trial-results.
    trial-records waits on trials-decision.
    trial-results waits on trial-records.
    trial-runner waits on trial-results.
    trial-sync waits on trial-results.
    Nothing waits on frontmatter-query-trial, schema-form-trial, step-trial-path-removed and trial-provenance-check.
    Implemented by pull requests: frontmatter-query-decision (#812), frontmatter-query-trial (#811), schema-form-trial (#791), step-trial-path-removed (#819), trial-provenance-check (#818), trial-records (#795), trial-results (#794), trial-runner (#793), trial-sync (#792) and trials-decision (#796).
  }
  step_1["frontmatter-query-decision"]
  step_2["frontmatter-query-trial"]
  step_3["schema-form-trial"]
  step_4["step-trial-path-removed"]
  step_5["trial-provenance-check"]
  step_6["trial-records"]
  step_7["trial-results"]
  step_8["trial-runner"]
  step_9["trial-sync"]
  step_10["trials-decision"]
  pr_812["Pull request #35;812"]
  pr_811["Pull request #35;811"]
  pr_791["Pull request #35;791"]
  pr_819["Pull request #35;819"]
  pr_818["Pull request #35;818"]
  pr_795["Pull request #35;795"]
  pr_794["Pull request #35;794"]
  pr_793["Pull request #35;793"]
  pr_792["Pull request #35;792"]
  pr_796["Pull request #35;796"]
  step_1 --> step_2
  step_8 --> step_2
  step_9 --> step_2
  step_8 --> step_3
  step_9 --> step_3
  step_9 --> step_4
  step_7 --> step_5
  step_10 --> step_6
  step_6 --> step_7
  step_7 --> step_8
  step_7 --> step_9
  step_1 -->|implemented by| pr_812
  step_2 -->|implemented by| pr_811
  step_3 -->|implemented by| pr_791
  step_4 -->|implemented by| pr_819
  step_5 -->|implemented by| pr_818
  step_6 -->|implemented by| pr_795
  step_7 -->|implemented by| pr_794
  step_8 -->|implemented by| pr_793
  step_9 -->|implemented by| pr_792
  step_10 -->|implemented by| pr_796
  click pr_812 "https://github.com/Ltilak13/ubiq/pull/812"
  click pr_811 "https://github.com/Ltilak13/ubiq/pull/811"
  click pr_791 "https://github.com/Ltilak13/ubiq/pull/791"
  click pr_819 "https://github.com/Ltilak13/ubiq/pull/819"
  click pr_818 "https://github.com/Ltilak13/ubiq/pull/818"
  click pr_795 "https://github.com/Ltilak13/ubiq/pull/795"
  click pr_794 "https://github.com/Ltilak13/ubiq/pull/794"
  click pr_793 "https://github.com/Ltilak13/ubiq/pull/793"
  click pr_792 "https://github.com/Ltilak13/ubiq/pull/792"
  click pr_796 "https://github.com/Ltilak13/ubiq/pull/796"
```

**Open the records**

- [Pull request #812](https://github.com/Ltilak13/ubiq/pull/812)
- [Pull request #811](https://github.com/Ltilak13/ubiq/pull/811)
- [Pull request #791](https://github.com/Ltilak13/ubiq/pull/791)
- [Pull request #819](https://github.com/Ltilak13/ubiq/pull/819)
- [Pull request #818](https://github.com/Ltilak13/ubiq/pull/818)
- [Pull request #795](https://github.com/Ltilak13/ubiq/pull/795)
- [Pull request #794](https://github.com/Ltilak13/ubiq/pull/794)
- [Pull request #793](https://github.com/Ltilak13/ubiq/pull/793)
- [Pull request #792](https://github.com/Ltilak13/ubiq/pull/792)
- [Pull request #796](https://github.com/Ltilak13/ubiq/pull/796)
<!-- /ubiq:map -->

</details>
