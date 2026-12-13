---
name: decision-first-stack
question: 118
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-13
by: proposed in a Claude Code session on 2026-12-13, for step decision-first-stack of plan decision-queue
options: [propose and accept in separate pull requests, accept every proposed decision when its pull request merges, accept a decision that opts in when its pull request merges, accept by an approving review, accept with ubiq decide in a follow-up pull request]
outcome:
  - A decision that work waits on is proposed in its own pull request, with `status proposed` and `accept_on_merge true`. An agent stacks the plan steps that build it on that pull request, one pull request per step, and goes on without the owner.
  - Merging the decision's pull request is the owner's acceptance. An agent never merges a pull request, so every merge is the owner's act. After the merge, a job on `main` records it. The decision gets `status accepted`, `decided` set to the merge date, and `by` set to "OWNER accepted it by merging pull request N". Each plan step whose `pr` names that pull request and cites no tests gets `status done` and a `review`.
  - The job accepts a decision only when the repository owner merged its pull request. Otherwise it leaves the record proposed and says why.
  - The decision gate fails a pull request whose base carries a merge-accept decision that `main` does not carry yet. So no layer above an open decision pull request can merge. The decision's own pull request stays green while it is proposed. The gate also fails it when a pull request was merged into its branch, because that work would land in the decision without its own review.
  - Merge-accept applies only to a record that carries `accept_on_merge true` when its pull request merges. A decision that is already on `main` as proposed, such as 0021 and 0022, keeps the old route until a pull request that adds the field merges.
  - The decision's pull request sets its plan `active` when the plan starts with the decision. The sync acts on `main` only, so no step issue opens before the merge.
  - To turn the decision down, the owner closes its pull request without merging. To change it, the owner says so and an agent pushes to the decision's branch and rebases the layers on it.
---

# Decide first, stack the work on the decision

A plan step often waits on a judgment that only the owner can make. Until now that
judgment held the agent too. The rule in
[propose and accept a decision](README.md#propose-and-accept-a-decision) lands a decision
in two pull requests: one proposes it, and a later one accepts it. Merging the proposal
does not accept it. The work that builds the decision starts only after the second pull
request merges.

The [decision queue plan](../plans/decision-queue.md) wants an owner whose only actions are
a pick or a merge. This decision makes the merge the pick. An agent opens the decision as
a pull request and builds the plan steps on it as pull requests stacked on it. The owner
reads the decision and the work together, and accepts both in order by merging. The work
cannot overtake the decision, because a check holds every layer above the decision red
until the decision merges.

Plan `fewer-commands` already works this way in pull request 652 and its stack, but under
the old rule: its decision record says that merging does not accept it.

## Options

- **Propose and accept in separate pull requests.** This is the current rule. The owner
  has to ask for a second pull request, and nothing stops a step that builds the decision
  from merging before the acceptance.
- **Accept every proposed decision when its pull request merges.** This is the simplest
  rule. It also changes the meaning of merges that are already open: pull request 527 was
  opened under the old rule, and merging it would accept decision 0023.
- **Accept a decision that opts in, when its pull request merges.** The record says
  `accept_on_merge: true`, so the reader of the pull request sees that merging accepts it.
  A record without the field keeps the old route. This is the outcome.
- **Accept by an approving review.** Agents open pull requests on the owner's account, and
  GitHub does not let an author approve their own pull request. A review also does not
  order the merges.
- **Accept with `ubiq decide` in a follow-up pull request.** This is the route that the
  decision queue planned. It still needs a second pull request after the owner has
  answered, and the stacked work has nothing to wait on.

For the gate, holding the layers red is the outcome. Two other options were turned down.
Opening the work only after the decision merges loses the point: the owner reviews the
decision without the work that shows what it means. Opening the layers as drafts is not
enforced, because anyone can mark a draft ready.

## What changes

| Before | After |
| --- | --- |
| Merging a proposal does not accept it. Acceptance is a second pull request. | Merging a proposal with `accept_on_merge: true` accepts it. A job on `main` records the acceptance. |
| Work that builds a decision waits for the acceptance to merge. | Work is stacked on the decision's pull request right away. The gate holds it red until the decision merges. |
| An agent merges a stack when the owner asks. | Only the owner merges. An agent opens pull requests and stacks them. |
| A plan step that tracks a decision is closed in the acceptance pull request. | The job closes it, with a `review` that says who merged and where. |

## How the parts fit

- **The field.** `accept_on_merge` is an optional boolean on a decision record, default
  `false` ([decision fields](README.md#fields)).
- **The gate.** A pull request is held while its base branch carries a record with
  `status: proposed` and `accept_on_merge: true` that `main` does not carry with that
  field. When the decision merges, `main` carries it, and the layers above turn green on
  their next run. The gate reads git only, so it also holds a layer whose decision pull
  request was closed: that work must be rebased off the decision or closed. A decision's
  own pull request is red only when another pull request merged into its branch.
- **Acceptance on `main`.** A job finds each record on `main` with `status: proposed` and
  `accept_on_merge: true`, the commit that added the field, and the pull request that
  brought that commit to `main`. If the repository owner merged that pull request, the job
  writes the acceptance and the tracking step's review, and commits it to `main` after the
  required checks pass, as the `record-prs` job does.
- **`ubiq decide`.** The decision queue keeps `ubiq decide` as the owner's view of
  what waits and as the route for an answer that the owner gives outside a merge, such as
  a pick from options in a chat. A merge-accept decision needs no `--pick`. When
  `decide-command` lands, the job writes the acceptance through it, so one piece of code
  writes every acceptance.

## Open points

- **Retroactivity.** Only a record that carries `accept_on_merge: true` when its pull
  request merges is accepted by the merge. Recommendation: accept 0021 and 0022 with one
  pull request each that adds the field and nothing else. The owner's merge of that pull
  request accepts the decision.
- **The owner's identity.** GitHub records `merged_by` as the user whose token merged.
  Agents use the owner's token, so a merge by an agent shows the owner as `merged_by`
  too. Pull request 651 was merged that way. The check against the owner stops a merge by
  another collaborator or by a bot. It cannot tell the owner from an agent, so the rule
  that agents never merge must hold. Recommendation: take the owner from the owner of
  `sync.repo` now, and from `sync.owner` once `queue-design` adds it.
- **A decision turned down or changed with work stacked on it.** Closing the decision's
  pull request leaves the layers above red, because their base still carries the
  proposal. Recommendation: an agent closes those layers, or rebases the ones that do not
  need the decision onto `main`. A change to the decision is a push to its branch, and the
  layers are rebased onto it. A turned-down decision is recorded on `main` only if the
  reason is worth keeping, in a pull request that adds the record with `status: rejected`
  and no `accept_on_merge`.
- **Issues opened before acceptance.** The sync acts on `main` only, so a plan that the
  decision's pull request activates opens its step issues when the decision merges, which
  is when it is accepted. A plan that is already active on `main` already has its issues.
  A step that names a `pr` gets no issue either way.
- **When a plan becomes active.** Recommendation: in the decision's pull request, when
  the plan starts with that decision. Activating the decision queue plan here also opens
  issues for its earlier steps, such as `queue-design`, when this decision merges. They
  are the plan's remaining work, and the plan uses #118 until it has its own issue.
- **What the gate cannot see.** The gate reads the pull request's base branch. A layer
  retargeted to `main` past its decision carries the proposal as its own change, so the
  gate treats it as a decision pull request. The sync's
  [stack check](../github-sync.md#stack-check) catches it, as long as each step `requires`
  the step that tracks the decision. A required check also governs merges into `main`
  only. A merge into a decision's branch is not blocked, but the gate then holds the
  decision's pull request red, so the merged work cannot reach `main`.
