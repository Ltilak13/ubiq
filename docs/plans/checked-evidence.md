---
name: checked-evidence
status: active
issue: 829
steps:
  evidence-citations:
    decides: evidence-citations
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
      - tests/test_formal_citations.py:
          - test_a_cited_invariant_that_the_model_does_not_define_is_e020
          - test_a_cited_model_file_that_does_not_exist_is_e020
          - test_a_cited_model_outside_the_repository_is_e020
          - test_an_unknown_checker_is_e020
          - test_each_checker_finds_a_definition_that_is_present
          - test_each_checker_misses_a_definition_that_is_absent
          - test_a_name_in_a_comment_or_inside_another_name_is_not_found
          - test_an_unprefixed_entry_is_still_judged_as_a_pytest_node_id
          - test_a_record_may_cite_a_test_and_a_model_together
          - test_a_formal_citation_is_judged_by_the_result_keyed_by_the_citation_as_written
          - test_the_runner_hands_pytest_the_cited_tests_and_no_formal_citation
    issue: 830
  cited-edit-ack:
    requires: []
    branch: claude/ubiq-merge-order-reorient-2ss9wx-cited-edit-ack
    base: main
    pr: 890
    checks:
      - tests/test_cited_test_edits.py:
          - test_an_edits_entry_for_the_edited_test_passes_without_a_rename
          - test_the_edit_without_an_edits_entry_still_fails
          - test_an_edits_entry_for_a_test_the_change_does_not_edit_is_reported
          - test_an_edits_entry_does_not_cover_another_cited_test
          - test_an_edits_entry_for_a_test_the_record_does_not_cite_is_reported
          - test_an_edits_entry_from_an_earlier_change_is_reported_when_the_record_changes
          - test_the_repository_schemas_accept_edits_on_a_step_a_criterion_and_a_feature
  evidence-strength:
    requires: [cited-formal-exists]
    branch: claude/evidence-strength
    base: main
    pr: 834
    checks:
      - tests/test_formal_citations.py:
          - test_each_kind_of_citation_has_one_strength
          - test_a_record_that_cites_only_tests_keeps_the_proof_text_it_had_before_strengths
          - test_the_proof_text_names_the_strength_of_each_citation
          - test_strengths_are_listed_for_each_citation_and_never_merged_into_one
          - test_judge_quotes_the_strengths_and_a_formal_citation_with_no_result_withholds_the_pass
          - test_the_closing_comment_of_a_step_names_the_strength_of_each_citation
    issue: 831
  claim-model:
    requires: [cited-formal-exists]
    issue: 832
    pr: [838]
    remaining: "Strict claim rules 1, 3, and 4, and the TLA+ model whose invariants the step cites."
  covered-drift:
    requires: [evidence-strength]
  testable-criteria:
    decides: testable-criteria
    requires: []
    branch: claude/exciting-darwin-zu3gv9
    base: main
    pr: 891
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision testable-criteria by merging pull request 891."
      at: 2f69e970ccdb61d53c45ea3dfe48c0beac5c5375
      date: 2026-12-18
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  moved-citations:
    requires: [testable-criteria]
    branch: claude/exciting-darwin-zu3gv9-moved-citations
    base: claude/exciting-darwin-zu3gv9
    pr: 893
    checks:
      - tests/test_cited_checks_fail_on_base.py:
          - test_a_goal_criterion_may_newly_cite_a_test_that_passes_at_the_base
          - test_a_plan_step_that_cites_the_same_passing_test_still_fails
          - test_a_feature_that_cites_a_passing_test_still_fails
  criterion-untestable-reason:
    requires: [moved-citations]
    branch: claude/exciting-darwin-zu3gv9-untestable-reason
    base: claude/exciting-darwin-zu3gv9-moved-citations
    pr: 892
    checks:
      - tests/test_goals.py:
          - test_a_partial_criterion_says_whether_it_needs_judgment_or_tests_not_yet_built
          - test_a_met_criterion_says_why_no_test_can_decide_it
      - tests/test_proof_check.py:
          - test_a_met_criterion_gives_its_reason_on_the_criterion_not_the_review
  atomic-claim:
    decides: atomic-step-claim
    requires: []
    branch: claude/atomic-claim-decision
    base: main
    pr: 837
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision atomic-step-claim by merging pull request 837."
      at: 74613dfbf2ccd76089a21ecdf61486f81634fb6b
      date: 2026-12-18
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  claim-command:
    requires: [atomic-claim]
    branch: claude/magical-edison-ev1vbk-checked-evidence
    base: main
    checks:
      - tests/test_claim.py:
          - test_a_ready_step_is_claimed_by_a_branch_that_starts_with_one_empty_commit
          - test_a_claim_that_exists_fails_and_names_the_holder
          - test_a_refusal_other_than_an_existing_branch_is_not_reported_as_a_holder
          - test_a_422_that_is_not_from_creating_the_branch_is_not_a_holder
          - test_a_step_that_is_not_ready_is_not_claimed_and_nothing_is_written
          - test_a_step_that_an_open_pull_request_covers_is_not_claimed
          - test_a_step_that_already_landed_is_not_claimed
          - test_without_a_token_nothing_is_claimed
          - test_an_unknown_plan_or_step_is_named
          - test_the_command_is_on_the_command_line
  next-shows-claims:
    requires: [claim-command]
  unclaimed-step-check:
    requires: [claim-command]
  claim-docs:
    requires: [next-shows-claims, unclaimed-step-check]
  grouped-checks:
    decides: grouped-checks
    requires: []
    branch: docs/grouped-checks-decision
    base: main
    pr: 901
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision grouped-checks by merging pull request 901."
      at: 137294bf9e7811e7709096b7172c647d88820f0c
      date: 2026-12-19
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  grouped-checks-build:
    requires: [grouped-checks]
    branch: feat/grouped-checks
    base: docs/grouped-checks-decision
    pr: 900
    checks:
      - tests/test_grouped_checks.py:
          - test_a_group_stands_for_the_node_ids_of_its_names_in_place
          - test_a_grouped_citation_of_tests_that_exist_passes
          - test_a_grouped_citation_of_a_missing_test_is_e020_at_the_line_of_its_name
          - test_a_group_whose_key_is_not_a_test_file_is_e020
          - test_a_node_id_written_as_a_string_is_e020_with_the_group_to_write
          - test_the_schema_rejects_a_node_id_written_as_a_string
          - test_a_feature_record_reads_the_node_ids_of_its_groups
          - test_the_schema_accepts_a_group_beside_strings
          - test_the_schema_rejects_a_malformed_group
          - test_a_malformed_group_is_e020_without_a_schema
          - test_e020_names_the_line_of_the_citation_not_a_longer_name_that_contains_it
          - test_a_test_cited_twice_is_reported_at_the_repeat
          - test_a_test_file_in_two_entries_of_checks_is_e020_at_the_repeat
          - test_a_test_file_in_two_groups_is_e020_once_per_repeat
          - test_the_same_test_file_in_two_records_is_not_a_repeat
  grouped-checks-style:
    requires: [grouped-checks-build]
    branch: claude/amazing-gauss-5tlu2n
    base: feat/grouped-checks
    pr: 963
    checks:
      - tests/test_group_checks.py:
          - test_a_canonical_record_has_no_problems
          - test_a_group_written_as_a_flow_list_is_reported_at_its_line
          - test_a_test_written_as_a_node_id_string_is_reported_at_its_line
          - test_a_test_file_in_two_entries_is_reported_at_the_repeat
          - test_a_checks_list_written_as_a_flow_list_is_reported_at_its_key
          - test_write_makes_each_case_canonical_and_touches_nothing_else
          - test_write_groups_by_file_in_order_of_first_appearance
          - test_write_keeps_every_cited_node_id_and_its_order_within_its_file
          - test_write_keeps_formal_citations_as_strings_in_place
          - test_write_is_idempotent_and_leaves_a_canonical_file_alone
          - test_write_leaves_a_list_with_a_comment_to_a_person
          - test_main_checks_and_writes_the_tracked_records_of_a_repository
          - test_every_checks_list_of_this_repository_is_in_block_groups
          - test_ci_and_agents_md_run_the_check
  partial-steps:
    decides: partial-steps
    requires: []
    branch: claude/quirky-volta-9u8n2m-partial-steps-decision
    base: main
    pr: 957
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision partial-steps by merging pull request 957."
      at: a9cc69f45f246a5b309a7cf9e4e9ad7d57f8d086
      date: 2026-12-20
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  partial-steps-build:
    requires: [partial-steps]
    branch: claude/quirky-volta-9u8n2m-partial-steps
    base: claude/quirky-volta-9u8n2m-partial-steps-decision
    checks:
      - tests/test_plan_records.py:
          - test_a_partial_step_with_a_pr_and_what_remains_validates
          - test_a_partial_step_needs_a_pr_and_no_route_to_proof
      - tests/test_record_scenarios.py:
          - test_a_partial_step_whose_pull_request_merged_reports_no_landing
      - tests/test_unrouted_steps.py:
          - test_a_partial_step_does_not_warn_and_a_merged_step_without_proof_still_does
    pr: 956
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
- `cited-edit-ack`: A step, criterion, or feature can acknowledge an edit to a test it cites with an
  `edits:` entry (`test`, `why`), so a refactor that keeps the assertions needs no renamed test.
  [cited_test_edits.py](../../scripts/cited_test_edits.py) accepts the entry for a cited test that the pull
  request edits, and reports an entry for a test the record does not cite, one for a test the pull request
  does not edit, and one left from an earlier pull request when a later one changes the record part.
- `evidence-strength`: The proof text names the strength of each citation, and a formal
  citation with no result withholds the pass.
- `claim-model`: A TLA+ model of how plan steps are claimed and closed lives in this
  repository, and a record cites its rules. The owner agrees to each rule in plain words
  before the model is written.
- `covered-drift`: A second decision says how a citation names the code it covers and the
  commit it was confirmed at. `ubiq check` then reports covered code that changed later.
- `testable-criteria`: The owner accepts [decision 0039](../decisions/0039-testable-criteria.md)
  by merging its pull request.
- `moved-citations`: The gate that fails a newly cited test that passes on the base lets a goal
  criterion cite one, because a goal criterion records the state of the repository, not new work.
  A plan step or a feature still fails.
- `criterion-untestable-reason`: A `partial` goal criterion sets `untestable` or
  `missing_checks`, a `met` one sets `untestable`, and `ubiq check` fails one that does not.
  Each `partial` criterion on `main` moves to `checks:`, gets a reason, or is split, in the
  same pull request.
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
- `grouped-checks`: The owner accepts [decision 0042](../decisions/0042-grouped-checks.md) by
  merging its pull request.
- `grouped-checks-build`: An entry of `checks:` can be a group of tests in one pytest file, and
  every reader of `checks:` sees the node ids the group stands for.
- `grouped-checks-style`: CI fails when a `checks:` list in this repository writes a group as a
  flow list, a test as a node id string, or one file's tests in two entries, and
  `scripts/group_checks.py --write` rewrites the list into block groups.
- `partial-steps`: The owner accepts [decision 0044](../decisions/0044-partial-steps.md) by
  merging its pull request.
- `partial-steps-build`: A step can set `remaining` to say that its merged pull requests
  delivered part of it. The sync reports no `step-landed` for it, W017 skips it, and step
  `claim-model` uses it.

A step gets `checks:` in the pull request that starts its work.

## Step order

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=acec4e87ff39 -->
```mermaid
flowchart LR
  accTitle: Which checked-evidence steps wait on which?
  accDescr {
    checked-evidence has 19 steps.
    No prerequisites: atomic-claim, cited-edit-ack, evidence-citations, grouped-checks, partial-steps and testable-criteria.
    cited-formal-exists waits on evidence-citations.
    claim-command waits on atomic-claim.
    claim-docs waits on next-shows-claims and unclaimed-step-check.
    claim-model waits on cited-formal-exists.
    covered-drift waits on evidence-strength.
    criterion-untestable-reason waits on moved-citations.
    evidence-strength waits on cited-formal-exists.
    grouped-checks-build waits on grouped-checks.
    grouped-checks-style waits on grouped-checks-build.
    moved-citations waits on testable-criteria.
    next-shows-claims waits on claim-command.
    partial-steps-build waits on partial-steps.
    unclaimed-step-check waits on claim-command.
    Nothing waits on cited-edit-ack, claim-docs, claim-model, covered-drift, criterion-untestable-reason, grouped-checks-style and partial-steps-build.
    Implemented by pull requests: atomic-claim (#837), cited-edit-ack (#890), cited-formal-exists (#835), claim-model (#838), criterion-untestable-reason (#892), evidence-citations (#826), evidence-strength (#834), grouped-checks (#901), grouped-checks-build (#900), grouped-checks-style (#963), moved-citations (#893), partial-steps (#957), partial-steps-build (#956) and testable-criteria (#891).
  }
  step_1["atomic-claim"]
  step_2["cited-edit-ack"]
  step_3["cited-formal-exists (#35;830)"]
  step_4["claim-command"]
  step_5["claim-docs"]
  step_6["claim-model (#35;832)"]
  step_7["covered-drift"]
  step_8["criterion-untestable-reason"]
  step_9["evidence-citations"]
  step_10["evidence-strength (#35;831)"]
  step_11["grouped-checks"]
  step_12["grouped-checks-build"]
  step_13["grouped-checks-style"]
  step_14["moved-citations"]
  step_15["next-shows-claims"]
  step_16["partial-steps"]
  step_17["partial-steps-build"]
  step_18["testable-criteria"]
  step_19["unclaimed-step-check"]
  pr_837["Pull request #35;837"]
  pr_890["Pull request #35;890"]
  pr_835["Pull request #35;835"]
  pr_838["Pull request #35;838"]
  pr_892["Pull request #35;892"]
  pr_826["Pull request #35;826"]
  pr_834["Pull request #35;834"]
  pr_901["Pull request #35;901"]
  pr_900["Pull request #35;900"]
  pr_963["Pull request #35;963"]
  pr_893["Pull request #35;893"]
  pr_957["Pull request #35;957"]
  pr_956["Pull request #35;956"]
  pr_891["Pull request #35;891"]
  step_9 --> step_3
  step_1 --> step_4
  step_15 --> step_5
  step_19 --> step_5
  step_3 --> step_6
  step_10 --> step_7
  step_14 --> step_8
  step_3 --> step_10
  step_11 --> step_12
  step_12 --> step_13
  step_18 --> step_14
  step_4 --> step_15
  step_16 --> step_17
  step_4 --> step_19
  step_1 -->|implemented by| pr_837
  step_2 -->|implemented by| pr_890
  step_3 -->|implemented by| pr_835
  step_6 -->|implemented by| pr_838
  step_8 -->|implemented by| pr_892
  step_9 -->|implemented by| pr_826
  step_10 -->|implemented by| pr_834
  step_11 -->|implemented by| pr_901
  step_12 -->|implemented by| pr_900
  step_13 -->|implemented by| pr_963
  step_14 -->|implemented by| pr_893
  step_16 -->|implemented by| pr_957
  step_17 -->|implemented by| pr_956
  step_18 -->|implemented by| pr_891
  click step_3 "https://github.com/Ltilak13/ubiq/issues/830"
  click step_6 "https://github.com/Ltilak13/ubiq/issues/832"
  click step_10 "https://github.com/Ltilak13/ubiq/issues/831"
  click pr_837 "https://github.com/Ltilak13/ubiq/pull/837"
  click pr_890 "https://github.com/Ltilak13/ubiq/pull/890"
  click pr_835 "https://github.com/Ltilak13/ubiq/pull/835"
  click pr_838 "https://github.com/Ltilak13/ubiq/pull/838"
  click pr_892 "https://github.com/Ltilak13/ubiq/pull/892"
  click pr_826 "https://github.com/Ltilak13/ubiq/pull/826"
  click pr_834 "https://github.com/Ltilak13/ubiq/pull/834"
  click pr_901 "https://github.com/Ltilak13/ubiq/pull/901"
  click pr_900 "https://github.com/Ltilak13/ubiq/pull/900"
  click pr_963 "https://github.com/Ltilak13/ubiq/pull/963"
  click pr_893 "https://github.com/Ltilak13/ubiq/pull/893"
  click pr_957 "https://github.com/Ltilak13/ubiq/pull/957"
  click pr_956 "https://github.com/Ltilak13/ubiq/pull/956"
  click pr_891 "https://github.com/Ltilak13/ubiq/pull/891"
```

**Open the records**

- [cited-formal-exists (#830)](https://github.com/Ltilak13/ubiq/issues/830)
- [claim-model (#832)](https://github.com/Ltilak13/ubiq/issues/832)
- [evidence-strength (#831)](https://github.com/Ltilak13/ubiq/issues/831)
- [Pull request #837](https://github.com/Ltilak13/ubiq/pull/837)
- [Pull request #890](https://github.com/Ltilak13/ubiq/pull/890)
- [Pull request #835](https://github.com/Ltilak13/ubiq/pull/835)
- [Pull request #838](https://github.com/Ltilak13/ubiq/pull/838)
- [Pull request #892](https://github.com/Ltilak13/ubiq/pull/892)
- [Pull request #826](https://github.com/Ltilak13/ubiq/pull/826)
- [Pull request #834](https://github.com/Ltilak13/ubiq/pull/834)
- [Pull request #901](https://github.com/Ltilak13/ubiq/pull/901)
- [Pull request #900](https://github.com/Ltilak13/ubiq/pull/900)
- [Pull request #963](https://github.com/Ltilak13/ubiq/pull/963)
- [Pull request #893](https://github.com/Ltilak13/ubiq/pull/893)
- [Pull request #957](https://github.com/Ltilak13/ubiq/pull/957)
- [Pull request #956](https://github.com/Ltilak13/ubiq/pull/956)
- [Pull request #891](https://github.com/Ltilak13/ubiq/pull/891)
<!-- /ubiq:map -->
