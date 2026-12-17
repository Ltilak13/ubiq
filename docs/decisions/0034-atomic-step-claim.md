---
name: atomic-step-claim
question: 832
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-17
by: proposed in a Claude Code session on 2026-12-17, for step atomic-claim of plan checked-evidence
built: false
options: [keep read then act and the contested-step note, open a draft pull request first as the claim, assign the step's issue or label it through the sync, commit a claim to the plan record on main, create a claim branch whose name the step fixes]
outcome:
  - "An agent claims a plan step by creating the branch `claim/PLAN/STEP` through GitHub's create-reference call. GitHub creates a reference only when it does not exist, so of two agents that claim one step, exactly one succeeds and the other gets an error."
  - "The claim branch is the step's work branch. It starts with one empty commit on the trunk whose message names the step and the session that holds it, so a draft pull request can open from it at once. The step's `branch` is that name."
  - "`ubiq claim PLAN STEP` makes the claim. It claims only a step that `ubiq next` lists as ready with GitHub read, and it exits non-zero, naming the holder, when the branch exists."
  - "`ubiq next` reads every claim in one call and lists a claimed step as held, with its holder, not as free. A claim branch that has had no open pull request for 24 hours is listed as stale."
  - "The sync check fails a pull request that works on a step, as `contested-step` reads it, when its head is not the step's claim branch or another open pull request already has that head. A step that nobody claimed keeps today's `contested-step` note."
  - "A claim ends when its branch is deleted. Merging deletes it, because the repository deletes head branches on merge. A holder that gives up closes its pull request and deletes the branch. Only the owner deletes a claim that another session holds."
---

# Claim a plan step atomically before starting it

Picking free work is read then act today
([picking free work](../plans/README.md#picking-free-work)). An agent runs `ubiq next`,
searches the pull requests, and later opens its own. Nothing reserves the step in between,
so two agents that read at the same moment both see it free and both start. The sync answers
with a `contested-step` note ([GitHub sync](../github-sync.md)), after the work is done twice.

The owner chose the strict form of the first claim rule: no step has two open pull requests
from different agents. A TLA+ model of the claim protocol, checked with TLC, breaks that rule
when finding a step free and opening the pull request are two steps, and keeps it when they
are one. This decision says which GitHub operation makes them one.

`question` is #832, the issue of step `claim-model` of
[plan checked-evidence](../plans/checked-evidence.md). `closes` is false: that step covers four
claim rules, and this decision settles the first.

## What GitHub can make atomic

A claim needs a compare-and-set: an operation that succeeds for one caller and fails for the
next. Every agent here acts as the same GitHub user, so nothing that records only who acted can
tell two agents apart.

| Operation | Fails when someone else got there first | Notes |
| --- | --- | --- |
| Create a reference (`POST git/refs`) | Yes: 422 when the reference exists | The only create-only operation open to agents. |
| Update a reference without force | Only when the move is not a fast-forward | Not a test of the current value. |
| Open a pull request | Only for a second open pull request with the same head and base | Two branches give two pull requests. |
| Assign an issue, add a label | No: both calls succeed | Every agent is the same user, so an assignee names no agent. |
| Comment on an issue | No | A comment appends. |
| Update a file on a branch (`PUT contents` with its `sha`) | Yes: 409 when the file changed | On the trunk it needs a push that the ruleset and the agents' rules forbid. |

## Options

Keeping read then act leaves the rule broken and the `contested-step` note as the only answer.
The model shows the break in two moves, and the incidents of concurrent sessions in this
repository show that it happens.

A draft pull request opened first narrows the window but does not close it. GitHub refuses a
second open pull request only when the head and base are the same, so two agents on two
branches both succeed. A draft pull request is atomic only when its branch name is fixed by the
step, and then the branch is the claim.

An issue assignee or a label set through the sync fails twice. Adding an assignee or a label
succeeds for every caller, and every agent is the same user. The sync also acts on `main` only,
so a claim made through it waits for a merge.

A claim commit on the plan record is atomic on one branch, through the file's `sha`. The branch
that matters is the trunk, and agents never push to it. Through a pull request, the claim
exists only once the owner merges, which is too late, and every claim would add a commit to the
trunk and race the `record-prs` job, which writes the same files.

A claim branch whose name the step fixes uses the one create-only operation GitHub offers. The
first `POST git/refs` for `claim/PLAN/STEP` succeeds, and every later one fails until the branch
is deleted. Deleting it releases the claim, and the repository already deletes a head branch
when its pull request merges.

## How it fits the existing flows

- `ubiq next` already lists, for a ready step, the open pull request whose head is the step's
  `branch` ([work that can start](../github-sync.md#work-that-can-start)). With a fixed branch
  name it can also see a claim that has no pull request yet, from one
  `GET git/matching-refs/heads/claim/` call.
- [Picking free work](../plans/README.md#picking-free-work) gains a last move: claim the step,
  and pick another when the claim fails. Its searches stay, because a claim says nothing about
  work that merged before the claim branch existed.
- `record-prs` is unchanged. It writes `pr` once the step lands, and the merge deletes the claim
  branch. A step whose work lands across several pull requests is claimed again for the next one.
- A decision-first stack claims each layer's step. The step that tracks the decision is claimed
  like any other.

## Consequences

- An agent that follows the protocol cannot hold a step that another agent holds. This is the
  atomic claim under which the model keeps the rule.
- GitHub cannot refuse to open a pull request by what it works on. An agent that skips
  `ubiq claim` can still open a second pull request; the sync check fails it, so the break is a
  red check, not a silent note.
- Branch names of plan work change from free names to `claim/PLAN/STEP`. A cloud session whose
  harness names its branch pushes the claim branch instead. The owner settled this on the
  date in `decided`: a claimed step's work branch is always `claim/PLAN/STEP`, so the claim
  needs no separate reference and no marker that ties a pull request to it.
- The empty claim commit stays on the branch unless the holder rebases it away. It reaches the
  trunk in the merge, as an empty commit.
- A session that dies holds its claim until the owner deletes the branch. `ubiq next` lists it
  as stale after 24 hours, so it is visible, but nothing deletes it on its own.
- Rule 3 of the claim model, no pull request on a step whose work merged, is not settled here.
  `ubiq claim` refuses a step that `ubiq next` lists as landed, which narrows it.

## Plan steps

These steps of [plan checked-evidence](../plans/checked-evidence.md) build it, each stacked on
this decision's pull request:

- `claim-command`: `ubiq claim PLAN STEP` creates the claim branch and fails, naming the
  holder, when it exists.
- `next-shows-claims`: `ubiq next` lists claimed and stale steps.
- `unclaimed-step-check`: the sync check fails a pull request on a claimed step whose head is not
  the claim branch.
- `claim-docs`: picking free work, [stacks](../agents/stacks.md), and
  [AGENTS.md](../../AGENTS.md) say to claim before starting.

Step `claim-model` then adds the claim to the model, and a record cites its `OneOpenPRPerStep`
invariant.

## Open points

- Whether a ruleset should stop anyone but the owner from deleting a `claim/` branch. Every
  agent acts as the owner's user, so a ruleset cannot tell them apart today.
- Whether 24 hours is the right age for a stale claim.
