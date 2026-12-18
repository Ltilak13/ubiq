---
name: checked-evidence
status: active
issue: 829
steps:
  evidence-citations:
    requires: []
    branch: claude/evidence-citations-decision
    base: main
    pr: 826
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision evidence-citations by merging pull request 826."
      at: 8b21674df0bee77dffba2de200ddfdc426f8653a
      date: 2026-12-17
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  cited-formal-exists:
    requires: [evidence-citations]
    branch: claude/cited-formal-exists
    base: main
    pr: 835
    checks:
      - tests/test_formal_citations.py::test_a_cited_invariant_that_the_model_does_not_define_is_e020
      - tests/test_formal_citations.py::test_a_cited_model_file_that_does_not_exist_is_e020
      - tests/test_formal_citations.py::test_a_cited_model_outside_the_repository_is_e020
      - tests/test_formal_citations.py::test_an_unknown_checker_is_e020
      - tests/test_formal_citations.py::test_each_checker_finds_a_definition_that_is_present
      - tests/test_formal_citations.py::test_each_checker_misses_a_definition_that_is_absent
      - tests/test_formal_citations.py::test_a_name_in_a_comment_or_inside_another_name_is_not_found
      - tests/test_formal_citations.py::test_an_unprefixed_entry_is_still_judged_as_a_pytest_node_id
      - tests/test_formal_citations.py::test_a_record_may_cite_a_test_and_a_model_together
      - tests/test_formal_citations.py::test_a_formal_citation_is_judged_by_the_result_keyed_by_the_citation_as_written
      - tests/test_formal_citations.py::test_the_runner_hands_pytest_the_cited_tests_and_no_formal_citation
    issue: 830
  evidence-strength:
    requires: [cited-formal-exists]
  claim-model:
    requires: [cited-formal-exists]
    issue: 832
    pr: [838]
  covered-drift:
    requires: [evidence-strength]
  atomic-claim:
    requires: []
    branch: claude/atomic-claim-decision
    base: main
    pr: 837
  claim-command:
    requires: [atomic-claim]
  next-shows-claims:
    requires: [claim-command]
  unclaimed-step-check:
    requires: [claim-command]
  claim-docs:
    requires: [next-shows-claims, unclaimed-step-check]
---

# Plan: checked evidence

A record can cite the tests that prove it, and `ubiq check` fails when a cited test is gone.
This plan gives a model check or a proof the same citation, so a record can say which formal
check stands behind a promise, and `ubiq check` can say when that check no longer exists.

[Decision 0030](../decisions/0030-evidence-citations.md) settles the citation form. It is
`proposed`: the pull request that adds it and this plan is the proposal, and the steps
stacked above it are its prototype
([propose and accept a decision](../decisions/README.md#propose-and-accept-a-decision)).
The plan works toward the
[checkable contracts and evidence goal](../goals/checkable-contracts-evidence-goal.md). No step
lists that goal in `advances` yet, because its criteria are deferred and its record is not
restated here.

## Steps

- `evidence-citations`: The owner accepts decision 0030 by merging its pull request.
- `cited-formal-exists`: `checks:` accepts `CHECKER:PATH#NAME`, and `ubiq check` reports E020
  for a citation whose file is missing or defines nothing of that name.
- `evidence-strength`: The proof text names the strength of each citation, and a formal
  citation with no result withholds the pass.
- `claim-model`: A TLA+ model of how plan steps are claimed and closed lives in this
  repository, and a record cites its rules. The owner agrees to each rule in plain words
  before the model is written.
- `covered-drift`: A second decision says how a citation names the code it covers and the
  commit it was confirmed at. `ubiq check` then reports covered code that changed later.
- `atomic-claim`: The owner accepts or rejects
  [decision 0034](../decisions/0034-atomic-step-claim.md), which says how an agent claims a
  step atomically, by merging or closing its pull request.
- `claim-command`: `ubiq claim PLAN STEP` creates the branch `claim/PLAN/STEP` and fails,
  naming the holder, when another session holds it.
- `next-shows-claims`: `ubiq next` lists a claimed step as held and a claim with no open pull
  request for 24 hours as stale.
- `unclaimed-step-check`: The sync check fails a pull request on a claimed step whose head is
  not the step's claim branch.
- `claim-docs`: Picking free work, the stacks guide, and AGENTS.md say to claim a step before
  starting it.

A step gets `checks:` in the pull request that starts its work.

## Step order

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=d5bbe61dfddf -->
```mermaid
flowchart LR
  accTitle: Which checked-evidence steps wait on which?
  accDescr {
    checked-evidence has 10 steps.
    No prerequisites: atomic-claim and evidence-citations.
    cited-formal-exists waits on evidence-citations.
    claim-command waits on atomic-claim.
    claim-docs waits on next-shows-claims and unclaimed-step-check.
    claim-model waits on cited-formal-exists.
    covered-drift waits on evidence-strength.
    evidence-strength waits on cited-formal-exists.
    next-shows-claims waits on claim-command.
    unclaimed-step-check waits on claim-command.
    Nothing waits on claim-docs, claim-model and covered-drift.
    Implemented by pull requests: atomic-claim (#837), cited-formal-exists (#835), claim-model (#838) and evidence-citations (#826).
  }
  step_1["atomic-claim"]
  step_2["cited-formal-exists (#35;830)"]
  step_3["claim-command"]
  step_4["claim-docs"]
  step_5["claim-model (#35;832)"]
  step_6["covered-drift"]
  step_7["evidence-citations"]
  step_8["evidence-strength"]
  step_9["next-shows-claims"]
  step_10["unclaimed-step-check"]
  pr_837["Pull request #35;837"]
  pr_835["Pull request #35;835"]
  pr_838["Pull request #35;838"]
  pr_826["Pull request #35;826"]
  step_7 --> step_2
  step_1 --> step_3
  step_9 --> step_4
  step_10 --> step_4
  step_2 --> step_5
  step_8 --> step_6
  step_2 --> step_8
  step_3 --> step_9
  step_3 --> step_10
  step_1 -->|implemented by| pr_837
  step_2 -->|implemented by| pr_835
  step_5 -->|implemented by| pr_838
  step_7 -->|implemented by| pr_826
  click step_2 "https://github.com/Ltilak13/ubiq/issues/830"
  click step_5 "https://github.com/Ltilak13/ubiq/issues/832"
  click pr_837 "https://github.com/Ltilak13/ubiq/pull/837"
  click pr_835 "https://github.com/Ltilak13/ubiq/pull/835"
  click pr_838 "https://github.com/Ltilak13/ubiq/pull/838"
  click pr_826 "https://github.com/Ltilak13/ubiq/pull/826"
```

**Open the records**

- [cited-formal-exists (#830)](https://github.com/Ltilak13/ubiq/issues/830)
- [claim-model (#832)](https://github.com/Ltilak13/ubiq/issues/832)
- [Pull request #837](https://github.com/Ltilak13/ubiq/pull/837)
- [Pull request #835](https://github.com/Ltilak13/ubiq/pull/835)
- [Pull request #838](https://github.com/Ltilak13/ubiq/pull/838)
- [Pull request #826](https://github.com/Ltilak13/ubiq/pull/826)
<!-- /ubiq:map -->
