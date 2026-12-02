---
name: frontmatter-tracking
status: active
issue: 118
priority: P1
trunk: main
steps:
  feature-records:
    issue: 70
    requires: []
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-issue-70
    base: main
    pr: 116
  goal-issue-hardening:
    requires: []
    scenario: true
    branch: fix-goal-issue-sync-hardening
    base: main
    pr: 114
  sync-github:
    issue: 119
    requires: [feature-records, goal-issue-hardening]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-sync-github
    base: claude/ecstatic-mendel-nkgz6t-issue-70
    pr: 132
  tracking-fields:
    issue: 120
    requires: [sync-github]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-tracking-fields
    base: claude/ecstatic-mendel-nkgz6t-sync-github
    pr: 135
  base-revision-drift-check:
    issue: 171
    requires: [sync-github]
    status: done
    review:
      by: Claude agent (automated review; no human has confirmed it)
      note: "Commit a164000 runs sync-check in a worktree at the pull request's base commit, with that revision's code and records, and sync-preview prints the head's plan as pending on merge without failing. tests/test_sync.py runs those ci.yml steps: a head commit that only adds a mirrored fact to the sync code shows its label in the preview and passes the check, and an issue missing on GitHub still fails it. PR #166 merged with the fix included. CI passes on main at 4416fc4."
      at: 4416fc476b23838c8e57f1d211ed47f021078ef5
      date: '2026-12-01'
  priority-inheritance:
    issue: 150
    requires: [tracking-fields, plan-records, base-revision-drift-check]
    scenario: true
    pr: 166
  requires-links:
    issue: 121
    requires: [tracking-fields]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-requires-links
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
    pr: 145
  part-of-sub-issues:
    issue: 122
    requires: [tracking-fields]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-part-of
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
    pr: 148
  feature-lifecycle:
    issue: 123
    requires: [tracking-fields]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-feature-lifecycle
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
    pr: 146
  plan-records:
    issue: 124
    requires: [tracking-fields]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-plan-records
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
    pr: 147
  detect-plan-step-cycles:
    issue: 149
    requires: [requires-links, plan-records]
    scenario: true
    pr: 165
  pr-stacks:
    issue: 125
    requires: [requires-links]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-pr-stacks
    base: claude/ecstatic-mendel-nkgz6t-requires-links
    pr: 162
  schema-edge-diagrams:
    issue: 126
    priority: P2
    requires: [tracking-fields, mermaid-blocks]
    branch: claude/ecstatic-mendel-nkgz6t-schema-edge-diagrams
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
  mermaid-blocks:
    issue: 59
    requires: [feature-records]
    scenario: true
    branch: claude/ecstatic-mendel-nkgz6t-issue-59
    base: main
    pr: 117
  workflow-records:
    issue: 133
    priority: P2
    requires: [tracking-fields, schema-edge-diagrams]
    branch: claude/ecstatic-mendel-nkgz6t-workflow-records
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
  view-sync:
    issue: 134
    priority: P3
    requires: [tracking-fields, schema-edge-diagrams]
    branch: claude/ecstatic-mendel-nkgz6t-view-sync
    base: claude/ecstatic-mendel-nkgz6t-tracking-fields
  backfill:
    issue: 127
    priority: P1
    requires: [feature-lifecycle, plan-records, pr-stacks, part-of-sub-issues, detect-plan-step-cycles, priority-inheritance]
    scenario: true
    branch: claude/loving-planck-3uzfaq-backed-issues
    base: claude/loving-planck-3uzfaq-criteria-backfill
    pr: 196
  step-proof:
    issue: 234
    priority: P1
    requires: []
    pr: 253
    status: done
    review:
      by: Claude agent (automated review; no human has confirmed it)
      note: "PR #253 lets a feature or plan step set `scenario: true`: the sync ships or closes it only when every tagged scenario passes on main, a failing one keeps the issue open or opens a regression, `ubiq check` reports E016 for a missing or stray tag and W011 for a shipped or done record with neither scenarios nor a review, and docs/github-sync.md and docs/features.md document both routes. tests/test_record_scenarios.py covers each acceptance criterion. CI passes on main."
      at: aa1213bc38f6113aea0ad35bf345935b3652a13f
      date: '2026-12-01'
  step-proof-closing:
    issue: 236
    priority: P1
    requires: [step-proof]
    pr: [247, 255]
    status: done
    review:
      by: Claude agent (automated review; no human has confirmed it)
      note: "PRs #247 and #255 close a proved step's issue with a comment naming its proof while the plan stays active, and report `step-landed`, not a close, when a listed pull request merged without proof (test_a_proved_step_closes_while_the_plan_stays_active and test_a_merged_pull_request_alone_is_not_proof in tests/test_record_scenarios.py). This repository's sync now closes steps on their own reviews. CI passes on main."
      at: aa1213bc38f6113aea0ad35bf345935b3652a13f
      date: '2026-12-01'
  plan-issue-closing:
    issue: 238
    priority: P3
    requires: [step-proof-closing]
    pr: 258
    status: done
    review:
      by: Claude agent (automated review; no human has confirmed it)
      note: "PR #258 closes a done plan's own issue with a comment listing each step and its proof, reports an active plan whose steps are all proved as `plan-complete` drift, and makes `ubiq check` report E019 for a done plan with an unproved step. tests/test_plan_closes_issue.py covers the three acceptance criteria. CI passes on main."
      at: aa1213bc38f6113aea0ad35bf345935b3652a13f
      date: '2026-12-01'
  proposed-plan-mirroring:
    issue: 237
    priority: P2
    requires: [step-proof-closing]
  unbacked-drift:
    issue: 235
    priority: P2
    requires: []
  stacked-closing-drift:
    issue: 239
    priority: P2
    requires: []
    pr: 260
    status: done
    review:
      by: Claude Code agent (automated review; no human has confirmed it)
      note: "PR #260 landed `pr-landed`: a merged stacked pull request whose head reached the trunk and that said it closes a still-open issue is reported with the issue, pull request and record (`landing_findings` in src/ubiq/sync.py; tests/test_pr_evidence.py passes on main)."
      at: 6dca28878d1b1d99da88862fc9a0942d913a1aba
      date: '2026-11-30'
  landed-base-check:
    issue: 240
    priority: P2
    requires: []
    pr: 260
    status: done
    review:
      by: Claude Code agent (automated review; no human has confirmed it)
      note: "PR #260 landed `stranded` (a pull request merged into an already-landed branch, head not on the trunk) and `base-landed` (an open pull request based on a landed branch; in a PR check only its own base counts), both failing sync-check (tests/test_pr_evidence.py passes on main)."
      at: 6dca28878d1b1d99da88862fc9a0942d913a1aba
      date: '2026-11-30'
  closed-without-proof:
    issue: 241
    priority: P2
    requires: []
  unreachable-criteria:
    issue: 242
    priority: P2
    requires: []
---

# Plan: frontmatter tracking

This plan sequences the work in the frontmatter tracking spec (#118). Its
frontmatter is the source for the order, branches, and pull requests of each
step. GitHub's sub-issues and blocked-by links on the spec mirror it.

## How to read the steps

- `requires` names the steps that must finish first. A step's pull request is
  stacked on the branch of the step it requires, recorded as `base`.
- `pr` is the pull request that implements the step, once it is open.
- A step whose requirements live on different branches (`sync-github`) is based
  on one and merges the other in. Its pull request shows the merged commits
  until that branch reaches `main`.
- An open pull request puts the step in review. Passing tagged scenarios or a
  recorded review prove the step is done.

## Status of this record

[The plan schema](../../.ubiq/schemas/plan.json) validates this record, and
`ubiq sync github` mirrors its steps. The `pr` of a step is still written by
hand: record it in the pull request that opens it, and check merged steps
against GitHub when the plan changes (#184 tracks deriving it).
