---
name: decision-queue
status: active
issue: 775
steps:
  decision-first-stack:
    requires: []
    branch: dq/decision-first-stack
    base: claude/agents-never-merge
    pr: 663
    status: done
    review:
      by: Ltilak13
      note: Decision 0025 lets the owner accept a decision by merging its pull request, and the owner merged pull request 663 on 2026-12-14.
      at: 6c967915509bdaa522ee9f99eb8f58141c001038
      date: 2026-12-14
      untestable: A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it.
  decision-gate:
    issue: 726
    requires: [decision-first-stack]
    branch: dq/decision-gate
    base: dq/decision-first-stack
    pr: 666
    checks:
      - tests/test_decision_gate.py::test_a_pull_request_stacked_above_an_unmerged_decision_is_noticed_and_does_not_fail
      - tests/test_decision_gate.py::test_the_decision_pull_request_passes_while_proposed_and_the_layer_passes_once_it_merges
      - tests/test_decision_gate.py::test_a_decision_on_the_old_route_holds_nothing
      - tests/test_decision_gate.py::test_opting_in_a_decision_already_on_main_holds_the_layers_above_it
      - tests/test_decision_gate.py::test_a_decision_pull_request_still_fails_when_work_was_merged_into_its_branch
      - tests/test_decision_gate.py::test_the_gate_runs_on_every_pull_request_and_reruns_when_its_base_changes
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  accept-on-merge:
    issue: 727
    requires: [decision-first-stack]
    branch: dq/accept-on-merge
    base: dq/decision-gate
    pr: 670
    checks:
      - tests/test_accept_merged_decisions.py::test_a_decision_merged_by_the_owner_is_accepted_with_who_merged_it_and_where
      - tests/test_accept_merged_decisions.py::test_the_step_that_tracks_the_decision_is_done_with_a_review_and_tested_steps_are_left_alone
      - tests/test_accept_merged_decisions.py::test_a_merge_by_anyone_but_the_owner_accepts_nothing
      - tests/test_accept_merged_decisions.py::test_a_decision_whose_pull_request_did_not_merge_into_the_trunk_stays_proposed
      - tests/test_accept_merged_decisions.py::test_a_decision_without_accept_on_merge_is_left_alone
      - tests/test_accept_merged_decisions.py::test_the_sync_workflow_records_acceptances_on_main_after_the_checks_pass
      - tests/test_accept_merged_decisions.py::test_the_acceptance_job_runs_only_commands_that_ubiq_has
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  decision-first-docs:
    issue: 728
    requires: [decision-gate, accept-on-merge]
    branch: dq/decision-first-docs
    base: dq/accept-on-merge
    pr: 671
    checks:
      - tests/test_decision_records.py::test_the_decision_first_stack_rule_has_one_home_that_the_guides_link_to
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  prototype-proposal:
    requires: [decision-first-stack]
    branch: dq/prototype-proposal
    base: main
    pr: 689
    checks:
      - tests/test_decision_records.py::test_the_decision_first_stack_record_holds_the_owners_answers
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  prototype-gate:
    requires: [decision-first-stack]
    branch: dq/prototype-gate
    base: dq/prototype-proposal
    pr: 688
    checks:
      - tests/test_decision_gate.py::test_a_layer_is_a_prototype_of_the_decision_and_the_notice_names_the_decision_and_its_pull_request
      - tests/test_decision_gate.py::test_the_gate_runs_again_when_a_layers_base_changes_and_never_reports_a_skip
      - tests/test_decision_gate.py::test_the_notice_names_the_pull_request_of_the_step_that_tracks_the_decision_not_the_layer_that_opted_it_in
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  stack-merge-accept:
    requires: [decision-first-stack]
    branch: dq/stack-merge-accept
    base: dq/prototype-gate
    pr: 687
    checks:
      - tests/test_accept_merged_decisions.py::test_a_decision_inside_a_stack_merged_in_one_action_is_accepted_by_its_own_pull_request
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  prototype-section:
    requires: [decision-first-stack]
    branch: dq/prototype-section
    base: dq/stack-merge-accept
    pr: 686
    checks:
      - tests/test_prototype_section.py::test_the_section_lists_each_open_layer_above_the_decision_with_its_step_and_the_tops_ci
      - tests/test_prototype_section.py::test_writing_replaces_only_the_section_and_reads_the_api_four_times
      - tests/test_prototype_section.py::test_a_dry_run_reads_and_writes_nothing_but_the_stack_and_the_checks
      - tests/test_prototype_section.py::test_a_decision_with_nothing_stacked_on_it_says_so
      - tests/test_prototype_section.py::test_the_gate_is_counted_with_the_passes_and_nothing_is_expected_to_fail
      - tests/test_prototype_section.py::test_cancelled_skipped_and_neutral_runs_are_not_failures
      - tests/test_prototype_section.py::test_a_check_with_several_runs_uses_the_latest_and_a_cancelled_rerun_never_hides_a_finished_one
      - tests/test_prototype_section.py::test_the_top_is_reported_at_its_current_head_not_the_stack_apis_stale_one
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  prototype-rule:
    requires: [decision-first-stack]
    branch: dq/prototype-rule
    base: dq/prototype-section
    pr: 685
    checks:
      - tests/test_decision_records.py::test_the_rule_makes_the_stack_a_prototype_that_agents_keep_green_and_build_top_down
      - tests/test_decision_gate.py::test_the_workflow_does_not_describe_the_gate_as_failing_or_required
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  owner-signs-reviews:
    requires: [decision-first-stack]
    branch: dq/owner-signs-reviews
    base: dq/prototype-rule
    pr: 684
    checks:
      - tests/test_review_signatures.py::test_the_rule_lives_where_reviews_are_defined_and_the_decision_rule_links_to_it
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  queue-without-decide:
    requires: [decision-first-stack]
    branch: dq/queue-without-decide
    base: dq/owner-signs-reviews
    pr: 683
    checks:
      - tests/test_decision_records.py::test_the_decision_queue_shows_the_queue_through_next_owner_and_adds_no_decide_command
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  gate-notice:
    requires: [decision-first-stack]
    branch: dq/gate-notice
    base: claude/pensive-davinci-6qfx60-goals-index
    pr: 699
    checks:
      - tests/test_decision_gate.py::test_the_prototype_outcome_exits_zero_and_says_so_in_a_notice_the_log_and_the_summary
      - tests/test_decision_gate.py::test_a_real_error_still_fails_the_gate
      - tests/test_decision_gate.py::test_work_merged_into_a_decision_branch_still_exits_nonzero
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  decision-pull-lookup:
    requires: [decision-first-stack]
    branch: dq/decision-pull-lookup
    base: dq/gate-notice
    pr: 716
    checks:
      - tests/test_decision_pull.py::test_the_by_line_names_the_step_and_its_pull_request_is_the_decisions
      - tests/test_decision_pull.py::test_a_decision_that_names_no_step_is_tracked_by_the_step_with_its_own_name_when_one_has_it
      - tests/test_decision_pull.py::test_decision_first_stack_resolves_to_its_own_proposal_pull_request_in_the_repository_records
      - tests/test_decision_gate.py::test_the_notice_names_the_pull_request_of_the_step_that_tracks_the_decision_not_the_layer_that_opted_it_in
      - tests/test_accept_merged_decisions.py::test_a_decision_opted_in_by_a_later_layer_is_accepted_by_the_pull_request_that_proposes_it
    edits:
      - test: tests/test_decision_pull.py::test_decision_first_stack_resolves_to_its_own_proposal_pull_request_in_the_repository_records
        why: "now reads the plans of docs/plans/done too (done-plans-aside), so a step of a done plan still resolves; assertions unchanged"
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  queue-design:
    requires: []
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  filed-decision-fields:
    requires: [queue-design]
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  question-issues:
    requires: [filed-decision-fields]
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  decide-command:
    requires: [filed-decision-fields]
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
  owner-next:
    requires: [decide-command]
    advances:
      - {goal: work-tracking-goal, criterion: AC13}
  unfiled-question-warning:
    requires: [filed-decision-fields]
    advances:
      - {goal: work-tracking-goal, criterion: AC12}
  track-work-filing:
    requires: [decide-command, owner-next]
    advances:
      - {goal: work-tracking-goal, criterion: AC11}
      - {goal: work-tracking-goal, criterion: AC13}
  backfill-questions:
    requires: [unfiled-question-warning, question-issues]
    advances:
      - {goal: work-tracking-goal, criterion: AC12}
---

# Plan: decision queue

This plan sequences criteria AC11, AC12, and AC13 of the
[work tracking goal](../goals/work-tracking-goal.md). Agents stop when a step needs a
judgment that only the owner can make. Today that question lives in a chat or a pull
request comment, where nothing finds it again, and the steps that wait on it look ready
or look abandoned. This plan makes each open question a record, gives the owner one
place to answer them, and gives the owner a "what do I do next" view beside the agent
view of `ubiq next`.

The owner writes nothing by hand. Every action this plan asks of the owner is a pick
from options an agent wrote, or a merge. Agents write the records, the issues come from
the sync, and the answers become records through a command that an agent runs.

## The loop

1. An agent reaches a judgment it cannot make. It files the question as a proposed
   decision record: the options, the option it recommends, and the evidence for that
   pick. The plan step or goal criterion that waits names the decision. The agent moves
   on to other ready work instead of waiting.
2. The owner asks an agent what to do next. The agent runs `ubiq next --owner`, which
   lists the decisions waiting on the owner, the pull requests waiting on the owner's
   review, and the judgments only the owner can make, most blocking first.
3. For each decision, the agent shows the owner, from that view, the question, the
   options, the recommendation, its evidence, and the decision's pull request with its
   prototype, one decision at a time.
4. The owner answers. The answer to a decision proposed in its own pull request with
   `accept_on_merge: true` is a merge of that pull request, and that merge is the only
   acceptance ([decision-first stack](../decisions/0025-decision-first-stack.md)). A job on
   `main` records the acceptance and closes the step that tracked it. To change the
   proposal, the owner comments on its pull request or asks an agent, and the agent amends
   the record. When the owner picks another option in a chat, the agent amends the record
   to that option, and the owner's merge accepts it. The decision becomes `accepted`, the
   step that tracked it is done, and `ubiq next` lists the steps that waited on it as
   ready.
5. `ubiq check` warns about a partial criterion or a stalled step that no filed question
   explains, so an agent that stops without filing one is caught.

## How to read the steps

- `decision-first-stack` records the
  [decision-first stack decision](../decisions/0025-decision-first-stack.md): a decision is
  proposed in its own pull request, the steps that build it are stacked on that pull
  request, and the owner's merge accepts it. The steps below build it, stacked on its pull
  request. It is done when the owner merges it, with the `review` that `accept-on-merge`
  writes.
- `decision-gate` adds a check for a pull request stacked above a decision pull request
  that has not merged, and fails a decision pull request that another pull request merged
  into. The check first failed every such layer. The owner decided on 2026-12-14 that it
  passes and says that the layer is a prototype instead, and is not required
  ([decision 0025](../decisions/0025-decision-first-stack.md#open-points)).
- `accept-on-merge` adds the job that records the acceptance on `main` after a decision
  pull request merges, as the `record-prs` job records a step's pull request.
- `decision-first-docs` gives the rule one home in
  [propose and accept a decision](../decisions/README.md#propose-and-accept-a-decision),
  and makes the agent guides and the track-work skill link to it.
- `prototype-proposal` amends the accepted decision record in place with the owner's answers
  to its open points, because pull request 663 merged the first draft before them: the stack above the decision is a prototype of it, the owner's merge of the
  decision's pull request is the only acceptance, and the owner merges a whole stack in one
  action. The steps after it build those answers.
- `prototype-gate` makes the gate say that each layer above an unmerged decision is a
  prototype of that decision, not accepted, naming the decision and its pull request, and
  makes it run again on the new base when a layer is retargeted. It said so in a failure
  until the owner's decision of 2026-12-14, and says so in a notice now.
- `stack-merge-accept` makes the acceptance job name the decision's own pull request when
  the owner merges a whole stack in one action, which GitHub ties to the bottom of the
  stack.
- `prototype-section` adds a script that writes, between markers in the decision's pull
  request body, its prototype: each layer stacked on it, the plan step of each, and the CI
  result of the top. The top's CI counts a cancelled, skipped, or neutral run as not run, not
  failed, and it reads the top's current head from its pull request, not from the stack API.
  Those two changes edit `test_writing_replaces_only_the_section_and_reads_the_api_four_times`
  and `test_a_dry_run_reads_and_writes_nothing_but_the_stack_and_the_checks`, which now expect
  the extra read of the top's pull request, and three new tests cite the new behavior.
- `prototype-rule` writes the rule: the stack is a prototype, the agents keep it green, the
  owner merges a stack in one action, how a proposal changes or is rejected, one stack per
  decision, and how an agent builds a stack from the top down to save the API quota.
- `owner-signs-reviews` says, where reviews are defined, that an agent proposes a `review`
  and the owner signs it by merging, and that an agent never puts its own name in `by`.
- `queue-without-decide` rewrites the loop, `decide-command`, `owner-next`, and
  `track-work-filing`: the owner's merge is the acceptance, `ubiq decide` is not added,
  and the queue shows through `ubiq next --owner`.
- `gate-notice` records the owner's decision of 2026-12-14 that `decision-gate` is not a
  required check: on a layer above an unaccepted decision it passes and says so in a
  notice, the log, and the job summary. A real error in the gate still fails it.
- `decision-pull-lookup` makes the gate and the acceptance job name a decision's pull request
  from the plan step that tracks the decision (`scripts/decision_pull.py`), not from the
  commit that first set `accept_on_merge`. A layer that sets the line later, or a rebase,
  had moved that commit onto another layer's pull request.
- `queue-design` is itself the first question in the queue. It records, in a proposed
  decision, the choices below that the owner should make before any code. Each choice
  lists the options and the plan's recommended pick:
  - Where a filed question lives. Recommended: a decision record with
    `status: proposed`, extended with the fields in `filed-decision-fields`. A proposed
    decision already holds a question, options, and an outcome, and the accept workflow
    already exists. The alternatives are a new `question` record kind, which duplicates
    those fields, and GitHub issues, which the owner would have to write and which the
    repository forbids writing by hand.
  - How "most blocking" is measured. Recommended: the number of open plan steps that
    wait on the decision, directly or through `requires`, plus the unmet criteria those
    steps advance; ties go to the older proposal, then to the name. The alternative is
    the highest `priority` among the waiting steps first, then that count.
  - What a stalled step is, given that `ubiq check` runs offline. Recommended: a step in
    an active plan whose `requires` are all done, that is not done, and whose frontmatter
    lines have not changed in a commit for `queue.stall_days` days (default 14). The
    check reads the date from git history, as `contested-step` maps changed lines to a
    step; with too little history, as in a shallow clone, it names the step it could not
    date and does not warn. The alternative is a `blocked` field that an agent sets when
    it stops, which catches only the agents that remember to set it.
  - Who the owner is. Recommended: `sync.owner` in `ubiq.yaml`, defaulting to the owner
    of `sync.repo`. Pull requests that agents open on the owner's account have the owner
    as their author, so the owner view cannot use "authored by someone else" to find what
    waits on review.
- `filed-decision-fields` adds the fields that make a proposed decision a filed question,
  following the [schema change workflow](../schema-workflow.md):
  - On a decision, `recommends` names one entry of `options`, and `evidence` lists what
    supports it, each entry a repository path with an anchor, a pull request, or an
    issue, in the shape a criterion's `support` uses. `ubiq check` rejects a `recommends`
    that is not one of the options, and a proposed decision without `recommends`.
  - On a plan step and on a goal criterion, `decision` names the decision it waits on,
    as a reference that `ubiq check` resolves. The waiting record owns the relationship,
    and ubiq derives the decision's list of waiting records
    ([architectural direction](../goals/README.md#architectural-direction)). A step that
    names an accepted or rejected decision no longer waits on it.
- `question-issues`: a decision's `question` is an issue number, and the owner must not
  write that issue. The sync opens the issue for a proposed decision that names none, with
  a marker, as it does for a criterion, and its body shows the options, the
  recommendation, and the evidence. `question` becomes optional while a decision is
  proposed and stays required once it is accepted. The answer comment and the close
  already follow [decision behavior](../github-sync.md#decision-behavior).
- `decide-command` builds the decision queue, not a command: `ubiq decide` is not added,
  because another decision fixes ubiq at 17 commands, and the owner's merge of a
  decision's pull request is the acceptance, so `decide --pick --write` is no longer the
  acceptance route. The queue is each proposed decision with its question, options,
  recommendation, evidence, its pull request, and the steps and criteria it blocks, most
  blocking first. `owner-next` shows it. A pick that the owner gives outside a merge
  becomes an amendment of the record in the decision's pull request, and the owner's
  merge accepts it ([decision-first stack](../decisions/0025-decision-first-stack.md)).
- `owner-next` adds `ubiq next --owner`, a view of the same report for the owner. The
  default view stays the agent's: the plan steps that can start. The owner view has three
  sections, each most blocking first:
  - Decisions waiting on you: the first entries of the decision queue, each with the
    pull request whose merge accepts it.
  - Pull requests waiting on your review: open pull requests that are not drafts, whose
    checks pass, and that the owner has not approved. A stack shows its bottom pull
    request, the one based on the trunk, with the pull requests stacked on it beneath it,
    because that is the one the owner can merge first. Each names the steps it lands and
    the steps that its merge makes ready.
  - Judgments waiting on you: the sync's `plan-complete` and `needs-attention` notes,
    and each partial criterion whose cited checks all pass and that has no review, so the
    owner only has to say whether it is met.

  Each entry ends with the command an agent runs to act on the owner's answer. Nothing
  in the view asks the owner to write an issue, a comment, or a record.
- `unfiled-question-warning` adds a `ubiq check` warning, never an error, for:
  - a `partial` criterion that no open plan step advances and that names no `decision`;
  - a stalled step, as `queue-design` defines it, that names no proposed `decision`.

  The warning says which decision to file and points at the track-work section that
  files it.
- `track-work-filing` changes the [track-work skill](../../skills/track-work/SKILL.md),
  following the [skill links rule](../../.cursor/rules/skill-links.mdc). Track-work is the
  loop an agent already follows to add and finish work, so it gains two sections instead
  of a new skill: "File a question", between doing the work and opening the pull request,
  which says to file the decision, link the waiting step, and continue with other ready
  work; and "Walk the owner through the queue", which says to read `ubiq next --owner`,
  ask one decision at a time with the recommendation first, and turn each answer into
  an amendment of the decision's pull request, which the owner merges. [Adding work](../agents/add-work.md) links to both. Whether the walk
  belongs in a separate skill, because the owner starts it and not the work, is a question
  this step files if its review raises it.
- `backfill-questions` files the questions that are open today so that the warning is
  quiet on `main`: for example, the decision that `view-baseline` of the
  [view sync plan](view-sync.md) records, and the decision that must reverse #118's rule
  before `github-adoption` starts. The pull request lists each partial criterion that the
  warning names, with the question filed for it or the step that already advances it.

Each step cites the tests that prove it in `checks:` before its work starts, following
[adding work](../agents/add-work.md). `queue-design` is a judgment: it is done when the
owner accepts its decision, with a `review` whose `untestable` says so.

## The plan's own issue

This plan names no `issue`. Its status is `active`, so the sync opens the plan's issue
([decision 0026](../decisions/0026-sync-opens-plan-issues.md)), and the issue of each step
becomes a sub-issue of it. The plan used to borrow #118, the issue that the work tracking goal
answers; #118 stays that goal's issue and no longer holds this plan's steps. The plan sets no
`priority`, so the sync leaves the new issue's labels to the
[frontmatter tracking plan](done/frontmatter-tracking.md). The plan became `active` in the pull
request of `decision-first-stack`, so the sync opens an issue for each step that names no `pr`
when that pull request merges. The `record-prs` job writes the number of the plan's issue into
`issue` once the sync has opened it.

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=69a6524870ca -->
```mermaid
flowchart LR
  accTitle: Which decision-queue steps wait on which?
  accDescr {
    decision-queue has 21 steps.
    No prerequisites: decision-first-stack and queue-design.
    accept-on-merge waits on decision-first-stack.
    backfill-questions waits on question-issues and unfiled-question-warning.
    decide-command waits on filed-decision-fields.
    decision-first-docs waits on accept-on-merge and decision-gate.
    decision-gate waits on decision-first-stack.
    decision-pull-lookup waits on decision-first-stack.
    filed-decision-fields waits on queue-design.
    gate-notice waits on decision-first-stack.
    owner-next waits on decide-command.
    owner-signs-reviews waits on decision-first-stack.
    prototype-gate waits on decision-first-stack.
    prototype-proposal waits on decision-first-stack.
    prototype-rule waits on decision-first-stack.
    prototype-section waits on decision-first-stack.
    question-issues waits on filed-decision-fields.
    queue-without-decide waits on decision-first-stack.
    stack-merge-accept waits on decision-first-stack.
    track-work-filing waits on decide-command and owner-next.
    unfiled-question-warning waits on filed-decision-fields.
    Nothing waits on backfill-questions, decision-first-docs, decision-pull-lookup, gate-notice, owner-signs-reviews, prototype-gate, prototype-proposal, prototype-rule, prototype-section, queue-without-decide, stack-merge-accept and track-work-filing.
    Implemented by pull requests: accept-on-merge (#670), decision-first-docs (#671), decision-first-stack (#663), decision-gate (#666), decision-pull-lookup (#716), gate-notice (#699), owner-signs-reviews (#684), prototype-gate (#688), prototype-proposal (#689), prototype-rule (#685), prototype-section (#686), queue-without-decide (#683) and stack-merge-accept (#687).
  }
  step_1["accept-on-merge (#35;727)"]
  step_2["backfill-questions"]
  step_3["decide-command"]
  step_4["decision-first-docs (#35;728)"]
  step_5["decision-first-stack"]
  step_6["decision-gate (#35;726)"]
  step_7["decision-pull-lookup"]
  step_8["filed-decision-fields"]
  step_9["gate-notice"]
  step_10["owner-next"]
  step_11["owner-signs-reviews"]
  step_12["prototype-gate"]
  step_13["prototype-proposal"]
  step_14["prototype-rule"]
  step_15["prototype-section"]
  step_16["question-issues"]
  step_17["queue-design"]
  step_18["queue-without-decide"]
  step_19["stack-merge-accept"]
  step_20["track-work-filing"]
  step_21["unfiled-question-warning"]
  pr_670["Pull request #35;670"]
  pr_671["Pull request #35;671"]
  pr_663["Pull request #35;663"]
  pr_666["Pull request #35;666"]
  pr_716["Pull request #35;716"]
  pr_699["Pull request #35;699"]
  pr_684["Pull request #35;684"]
  pr_688["Pull request #35;688"]
  pr_689["Pull request #35;689"]
  pr_685["Pull request #35;685"]
  pr_686["Pull request #35;686"]
  pr_683["Pull request #35;683"]
  pr_687["Pull request #35;687"]
  step_5 --> step_1
  step_16 --> step_2
  step_21 --> step_2
  step_8 --> step_3
  step_1 --> step_4
  step_6 --> step_4
  step_5 --> step_6
  step_5 --> step_7
  step_17 --> step_8
  step_5 --> step_9
  step_3 --> step_10
  step_5 --> step_11
  step_5 --> step_12
  step_5 --> step_13
  step_5 --> step_14
  step_5 --> step_15
  step_8 --> step_16
  step_5 --> step_18
  step_5 --> step_19
  step_3 --> step_20
  step_10 --> step_20
  step_8 --> step_21
  step_1 -->|implemented by| pr_670
  step_4 -->|implemented by| pr_671
  step_5 -->|implemented by| pr_663
  step_6 -->|implemented by| pr_666
  step_7 -->|implemented by| pr_716
  step_9 -->|implemented by| pr_699
  step_11 -->|implemented by| pr_684
  step_12 -->|implemented by| pr_688
  step_13 -->|implemented by| pr_689
  step_14 -->|implemented by| pr_685
  step_15 -->|implemented by| pr_686
  step_18 -->|implemented by| pr_683
  step_19 -->|implemented by| pr_687
  click step_1 "https://github.com/Ltilak13/ubiq/issues/727"
  click step_4 "https://github.com/Ltilak13/ubiq/issues/728"
  click step_6 "https://github.com/Ltilak13/ubiq/issues/726"
  click pr_670 "https://github.com/Ltilak13/ubiq/pull/670"
  click pr_671 "https://github.com/Ltilak13/ubiq/pull/671"
  click pr_663 "https://github.com/Ltilak13/ubiq/pull/663"
  click pr_666 "https://github.com/Ltilak13/ubiq/pull/666"
  click pr_716 "https://github.com/Ltilak13/ubiq/pull/716"
  click pr_699 "https://github.com/Ltilak13/ubiq/pull/699"
  click pr_684 "https://github.com/Ltilak13/ubiq/pull/684"
  click pr_688 "https://github.com/Ltilak13/ubiq/pull/688"
  click pr_689 "https://github.com/Ltilak13/ubiq/pull/689"
  click pr_685 "https://github.com/Ltilak13/ubiq/pull/685"
  click pr_686 "https://github.com/Ltilak13/ubiq/pull/686"
  click pr_683 "https://github.com/Ltilak13/ubiq/pull/683"
  click pr_687 "https://github.com/Ltilak13/ubiq/pull/687"
```

**Open the records**

- [accept-on-merge (#727)](https://github.com/Ltilak13/ubiq/issues/727)
- [decision-first-docs (#728)](https://github.com/Ltilak13/ubiq/issues/728)
- [decision-gate (#726)](https://github.com/Ltilak13/ubiq/issues/726)
- [Pull request #670](https://github.com/Ltilak13/ubiq/pull/670)
- [Pull request #671](https://github.com/Ltilak13/ubiq/pull/671)
- [Pull request #663](https://github.com/Ltilak13/ubiq/pull/663)
- [Pull request #666](https://github.com/Ltilak13/ubiq/pull/666)
- [Pull request #716](https://github.com/Ltilak13/ubiq/pull/716)
- [Pull request #699](https://github.com/Ltilak13/ubiq/pull/699)
- [Pull request #684](https://github.com/Ltilak13/ubiq/pull/684)
- [Pull request #688](https://github.com/Ltilak13/ubiq/pull/688)
- [Pull request #689](https://github.com/Ltilak13/ubiq/pull/689)
- [Pull request #685](https://github.com/Ltilak13/ubiq/pull/685)
- [Pull request #686](https://github.com/Ltilak13/ubiq/pull/686)
- [Pull request #683](https://github.com/Ltilak13/ubiq/pull/683)
- [Pull request #687](https://github.com/Ltilak13/ubiq/pull/687)
<!-- /ubiq:map -->

</details>
