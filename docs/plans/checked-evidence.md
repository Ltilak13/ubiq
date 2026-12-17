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
  evidence-strength:
    requires: [cited-formal-exists]
  claim-model:
    requires: [cited-formal-exists]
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

<!-- ubiq:map preset=plan-prerequisites base=53dc4ca726e2 -->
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
    Implemented by pull requests: atomic-claim (#837) and evidence-citations (#826).
  }
  step_1["atomic-claim"]
  step_2["cited-formal-exists"]
  step_3["claim-command"]
  step_4["claim-docs"]
  step_5["claim-model"]
  step_6["covered-drift"]
  step_7["evidence-citations"]
  step_8["evidence-strength"]
  step_9["next-shows-claims"]
  step_10["unclaimed-step-check"]
  pr_837["Pull request #35;837"]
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
  step_7 -->|implemented by| pr_826
  click pr_837 "https://github.com/Ltilak13/ubiq/pull/837"
  click pr_826 "https://github.com/Ltilak13/ubiq/pull/826"
```

**Open the records**

- [Pull request #837](https://github.com/Ltilak13/ubiq/pull/837)
- [Pull request #826](https://github.com/Ltilak13/ubiq/pull/826)
<!-- /ubiq:map -->
