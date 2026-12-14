---
name: decision-first-stack
question: 118
status: accepted
closes: false
accept_on_merge: true
built: true
decided: 2026-12-14
by: "Ltilak13 accepted it by merging pull request 663 on 2026-12-14"
options: [propose and accept in separate pull requests, accept every proposed decision when its pull request merges, accept a decision that opts in when its pull request merges, accept by an approving review, accept with ubiq decide in a follow-up pull request]
outcome:
  - A decision that work waits on is proposed in its own pull request, with `status proposed` and `accept_on_merge true`. That pull request is the proposal. An agent stacks the plan steps that build it on that pull request, one pull request per step, and goes on without the owner. The stack above the decision is a prototype of the decision.
  - Merging the decision's pull request is the only act of acceptance. No layer above it is accepted on its own. An agent never merges a pull request, so every merge is the owner's act. After the merge, a job on `main` records it. The decision gets `status accepted`, `decided` set to the merge date, and `by` set to "OWNER accepted it by merging pull request N". Each plan step whose `pr` names that pull request and cites no tests gets `status done` and a `review`.
  - The job accepts a decision only when the repository owner merged its pull request. Otherwise it leaves the record proposed and says why.
  - 'The decision gate marks each pull request whose base carries a merge-accept decision that `main` does not carry yet. It passes, and says "Prototype of decision NAME, not accepted (PR #N)" in its log, as a notice annotation, and in the job summary, naming the decision and its pull request. It is not a required check. The decision''s own pull request stays green while it is proposed. The gate still fails that pull request when another pull request was merged into its branch, because that work would land in the decision without its own review, and it fails when it cannot read the records.'
  - The owner merges a whole stack in one action. GitHub's stack merge lands the top of the stack in one merge commit and marks every layer merged, so the decision lands with its prototype.
  - Green stacks are a duty of the agents, not a lock on the owner. An agent asks for a merge only when the top of the stack is green. Nothing blocks the owner from merging a decision whose prototype is red.
  - The decision's pull request carries a generated section that lists its prototype, with each layer's pull request, its plan step, and the CI result of the top.
  - To change a proposal, the owner comments on its pull request or asks an agent. An agent amends the record and reworks the layers. Closing the decision's pull request rejects it.
  - Each decision has its own stack. Independent stacks may be open together. Within a stack, the stack order is the merge order.
  - An agent proposes a `review` and the owner signs it by merging. An agent never puts its own name in a review's `by`.
  - The command `ubiq decide` is not added, and a pick recorded with `--pick --write` is not the acceptance route. The owner sees the queue through `ubiq next --owner`.
  - Merge-accept applies only to a record that carries `accept_on_merge true` when its pull request merges. A decision that is already on `main` as proposed, such as 0021 and 0022, keeps the old route until a pull request that adds the field merges.
  - The decision's pull request sets its plan `active` when the plan starts with the decision. The sync acts on `main` only, so no step issue opens before the merge.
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
reads the decision and the work together. The decision's pull request is the proposal, and
the stack above it is a prototype of it: the work shows what the decision means, but no
layer is accepted on its own. The owner's merge of the decision's pull request is the only
act of acceptance, and the owner merges the whole stack in one action. A check
marks every layer above the decision as a prototype until the decision merges. It does not
block anything: the stack's own order, with the layer's base on the branch below, keeps a
layer from reaching `main` ahead of the decision.

The owner answered the open points of the first draft: the meaning of the
stack, the one-action merge, green stacks as the agents' duty, the prototype section, how a
proposal changes, one stack per decision, who signs a review, and `ubiq decide`. The owner
merged pull request 663 before the amendment that records those answers, so `main` accepted
the first draft. Pull request 689 amends the accepted record in place, and the owner's merge
of it accepts the amendment. The record stays `accepted`, and `decided` and `by` still name
the acceptance of the first draft.

The owner decided, in a Claude Code session, that `decision-gate` is not a
required check and no longer fails on a prototype layer: it passes and says "Prototype of
decision NAME, not accepted (PR #N)" in its log, as a notice annotation, and in the job
summary. This record was amended to match, and so were the gate, its workflow, and the
rules that named a failing gate. The owner's reasons are under
[the gate and the one-action merge](#open-points).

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

For the gate, marking the layers is the outcome, and the owner turned down holding them red
(see [the gate and the one-action merge](#open-points)). Two other options were turned down.
Opening the work only after the decision merges loses the point: the owner reviews the
decision without the work that shows what it means. Opening the layers as drafts is not
enforced, because anyone can mark a draft ready.

## What changes

| Before | After |
| --- | --- |
| Merging a proposal does not accept it. Acceptance is a second pull request. | Merging a proposal with `accept_on_merge: true` accepts it. A job on `main` records the acceptance. |
| Work that builds a decision waits for the acceptance to merge. | Work is stacked on the decision's pull request right away. The gate marks it as a prototype, not accepted, until the decision merges, and passes. |
| An agent merges a stack when the owner asks. | Only the owner merges, a whole stack in one action. An agent opens pull requests and stacks them. |
| The repository keeps one linear stack. | Each decision has its own stack, and independent stacks may be open together. |
| An agent signs a `review` with its own name. | An agent proposes a `review`, and the owner signs it by merging. |
| A plan step that tracks a decision is closed in the acceptance pull request. | The job closes it, with a `review` that says who merged and where. |

## How the parts fit

- **The field.** `accept_on_merge` is an optional boolean on a decision record, default
  `false` ([decision fields](README.md#fields)).
- **The gate.** A pull request is held while its base branch carries a record with
  `status: proposed` and `accept_on_merge: true` that `main` does not carry with that
  field. When the decision merges, `main` carries it, and the layers above stop being
  marked on their next run. Each notice says "Prototype of decision NAME, not accepted"
  and names the decision's pull request, and the check passes. The gate runs again when a layer's base changes, which is
  what GitHub does to the layer above when the owner merges the decision on its own. A
  one-action stack merge changes no base (see the open points). The gate reads
  git, and the plan records for the decision's pull request, so it also holds a layer whose
  decision pull request was closed: that work must be rebased off the decision or closed. A
  decision's own pull request fails only when another pull request merged into its branch.
- **The prototype section.** A script renders, in the decision's pull request body, the
  layers above it, the plan step of each, and the CI result of the top, from the stack API,
  the plan records, and the top's check runs.
- **Acceptance on `main`.** A job finds each record on `main` with `status: proposed` and
  `accept_on_merge: true`, the commit that added the field, and the pull request that
  brought that commit to `main`. If the repository owner merged that pull request, the job
  writes the acceptance and the tracking step's review, and commits it to `main` after the
  required checks pass, as the `record-prs` job does.
- **`ubiq decide`.** It does not become a command: another decision fixes ubiq at 17
  commands, and with the merge as the acceptance, `decide --pick --write` is no longer
  the acceptance route. The owner sees what waits through `ubiq next --owner`.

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
- **A decision turned down or changed with work stacked on it.** The owner changes a
  proposal by commenting on its pull request or by asking an agent. The agent amends the
  record, in the decision's pull request or in a layer above it, and reworks the layers.
  Closing the decision's pull request rejects it, and leaves the layers above marked as
  prototypes, because their base still carries the proposal. An agent closes those layers, or rebases the ones
  that do not need the decision onto `main`. A turned-down decision is recorded on `main` only if the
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
- **The gate and the one-action merge.** The owner answered in a Claude Code
  session: `decision-gate` is not a required check, and it no longer fails on a
  prototype layer. It passes, and says "Prototype of decision NAME, not accepted (PR #N)"
  in its log, as a `::notice` annotation, and in the job summary. The reasons: GitHub
  merged the 8-layer stack of plan `fewer-commands` in one action as one merge commit of
  the top into `main`, and marked every layer merged with that commit, so the top's gate
  would still be failing when the owner merges and a required gate would refuse the
  normal merge. A layer's base is the branch below it, so a layer merged alone does not
  reach `main`. A check that is red on every decision-first stack teaches people to
  ignore red, and contradicts the duty to keep stacks green. A real error in the gate
  (it cannot read the records, a malformed decision, an API failure it cannot interpret)
  still fails it, and so does work merged into a decision's branch. Accepted cost:
  nothing mechanical stops a prototype layer from being retargeted to `main` and merged
  alone. That is acceptable while the owner is the only one who merges; revisit it if
  others merge. The stack itself orders the merges: merging a layer of a GitHub stack
  merges every layer below it, the decision included.
- **What the gate cannot see.** The gate reads the pull request's base branch. A layer
  retargeted to `main` past its decision carries the proposal as its own change, so the
  gate treats it as a decision pull request. The sync's
  [stack check](../github-sync.md#stack-check) catches it, as long as each step `requires`
  the step that tracks the decision. A merge into a decision's branch is not blocked,
  but the gate then fails the decision's pull request, so the merged work cannot reach
  `main` unnoticed.
