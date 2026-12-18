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
    branch: claude/evidence-strength
    base: main
    pr: 834
    checks:
      - tests/test_formal_citations.py::test_each_kind_of_citation_has_one_strength
      - tests/test_formal_citations.py::test_a_record_that_cites_only_tests_keeps_the_proof_text_it_had_before_strengths
      - tests/test_formal_citations.py::test_the_proof_text_names_the_strength_of_each_citation
      - tests/test_formal_citations.py::test_strengths_are_listed_for_each_citation_and_never_merged_into_one
      - tests/test_formal_citations.py::test_judge_quotes_the_strengths_and_a_formal_citation_with_no_result_withholds_the_pass
      - tests/test_formal_citations.py::test_the_closing_comment_of_a_step_names_the_strength_of_each_citation
    issue: 831
  claim-model:
    requires: [cited-formal-exists]
    issue: 832
    pr: [838]
  covered-drift:
    requires: [evidence-strength]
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

A step gets `checks:` in the pull request that starts its work.

## Step order

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=3b3080ff9b1f -->
```mermaid
flowchart LR
  accTitle: Which checked-evidence steps wait on which?
  accDescr {
    checked-evidence has 5 steps.
    No prerequisites: evidence-citations.
    cited-formal-exists waits on evidence-citations.
    claim-model waits on cited-formal-exists.
    covered-drift waits on evidence-strength.
    evidence-strength waits on cited-formal-exists.
    Nothing waits on claim-model and covered-drift.
    Implemented by pull requests: cited-formal-exists (#835), claim-model (#838), evidence-citations (#826) and evidence-strength (#834).
  }
  step_1["cited-formal-exists (#35;830)"]
  step_2["claim-model (#35;832)"]
  step_3["covered-drift"]
  step_4["evidence-citations"]
  step_5["evidence-strength (#35;831)"]
  pr_835["Pull request #35;835"]
  pr_838["Pull request #35;838"]
  pr_826["Pull request #35;826"]
  pr_834["Pull request #35;834"]
  step_4 --> step_1
  step_1 --> step_2
  step_5 --> step_3
  step_1 --> step_5
  step_1 -->|implemented by| pr_835
  step_2 -->|implemented by| pr_838
  step_4 -->|implemented by| pr_826
  step_5 -->|implemented by| pr_834
  click step_1 "https://github.com/Ltilak13/ubiq/issues/830"
  click step_2 "https://github.com/Ltilak13/ubiq/issues/832"
  click step_5 "https://github.com/Ltilak13/ubiq/issues/831"
  click pr_835 "https://github.com/Ltilak13/ubiq/pull/835"
  click pr_838 "https://github.com/Ltilak13/ubiq/pull/838"
  click pr_826 "https://github.com/Ltilak13/ubiq/pull/826"
  click pr_834 "https://github.com/Ltilak13/ubiq/pull/834"
```

**Open the records**

- [cited-formal-exists (#830)](https://github.com/Ltilak13/ubiq/issues/830)
- [claim-model (#832)](https://github.com/Ltilak13/ubiq/issues/832)
- [evidence-strength (#831)](https://github.com/Ltilak13/ubiq/issues/831)
- [Pull request #835](https://github.com/Ltilak13/ubiq/pull/835)
- [Pull request #838](https://github.com/Ltilak13/ubiq/pull/838)
- [Pull request #826](https://github.com/Ltilak13/ubiq/pull/826)
- [Pull request #834](https://github.com/Ltilak13/ubiq/pull/834)
<!-- /ubiq:map -->
