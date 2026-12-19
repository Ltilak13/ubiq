---
name: decision-list-without-proposals
question: 289
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-17
by: proposed in a Claude Code session on 2026-12-17, for step decision-list-conflicts of plan view-sync
built: false
options: [keep a row for each proposed decision, commit the list only on main and let a pull request check accept a stale list, generate one fragment for each decision and assemble the list on main, remove the columns that the acceptance job changes, list only decided decisions]
outcome:
  - "The generated list in `docs/decisions/README.md` has a row only for a decision whose status is `accepted`, `superseded`, or `rejected`. A `proposed` decision has no row."
  - "A pull request that proposes a decision does not change `docs/decisions/README.md`. The row appears when the decision is accepted: on `main` by the `accept-decisions` job, or in the pull request that records an acceptance made outside a merge."
  - "`ubiq check` still reports E009 when the list differs from the records, on every branch. No mode and no exception is added, so `main` never holds a stale list."
  - "The `Built` column shows `yes` or `no` for an accepted decision and `-` for a superseded or rejected one."
  - "The step that builds this changes the spec, the `built` description in `decision.yaml`, step 1 of the propose section of the decisions README, and the row for a proposed decision in the cited test `test_index_shows_whether_an_accepted_decision_is_built`, with the record of step `decisions-log-state` of plan simplification-2 that cites it."
---

# List only decided decisions in the generated decision list

Each pull request that proposes a decision adds its own row at the end of the generated
list in [the decisions README](README.md), because `ubiq check` fails while the list differs
from the records. When one of those pull requests merges, the `accept-decisions` job commits
to `main`, sets the decision `accepted`, and regenerates the list. Every other open decision
pull request then conflicts in the README: two pull requests that both insert after the same
last row conflict whichever of them merges first. GitHub runs no CI on a pull request that
conflicts, so each one waits for someone to merge `main` into it.

After the acceptance commit 12e293ab, `git merge-tree` of `main` with each open decision
pull request conflicts in `docs/decisions/README.md` and nowhere else, for pull requests
851, 837, 806, and 812. Pull request 764 had the same conflict earlier the same day. This is the case
that criterion AC10 of the [human-agent readability goal](../goals/human-agent-readability-goal.md)
names: parallel pull requests that add unrelated records conflict in a generated view.
`question` is #289, the issue of that criterion. `closes` is false, because AC10 covers
other generated views too.

## Options

- **Keep a row for each proposed decision.** Every merge of a decision pull request makes
  every other open one conflict. The cost grows with the number of open proposals, and the
  decision-first stack of [decision 0025](0025-decision-first-stack.md) keeps several open.
- **Commit the list only on `main`, and let a pull request check accept a stale list.** A
  pull request would not touch the README. But `ubiq check` would need a mode that ignores
  E009 for this one list, the merge commit on `main` would hold a stale list until a job
  rewrites it, and the job would have to run for every merge that adds a decision, not only
  for an `accept_on_merge` one. An exact check becomes a conditional one.
- **Generate one fragment for each decision and assemble the list on `main`.** GitHub
  renders no include, so the README must still hold the assembled table. When the pull
  request assembles it, the conflict stays. When only `main` does, this is the previous
  option with extra files, and the records are already one file for each decision.
- **Remove the columns that the acceptance job changes.** Without `Status`, `Decided`, and
  `Built`, the acceptance commit does not touch the README. The two pull requests still
  insert after the same last row, so the second still conflicts. The simulation below shows
  the conflict with this change, and the list loses the facts it exists to show.
- **List only decided decisions.** This is the outcome. A proposed decision is not settled
  direction, and its pull request is where it is reviewed. Leaving it out of the list means
  that a proposal changes only its own record file and the plan that tracks it, and the
  only edits to the list are acceptances. The check stays exact on every branch.

A custom merge driver in `.gitattributes`, such as `merge=union`, is not an option. GitHub
computes mergeability with its own merge, and users report that it ignores the attribute
([community discussion 9288](https://github.com/orgs/community/discussions/9288)). GitHub's
documentation does not state the behavior either way, so nothing here relies on it.

## Simulation

A scratch clone of `main` at 12e293ab, with the generator of each option, proposes decisions
0038 (pull request A) and 0039 (pull request B) from the same base, merges A, applies the
acceptance job's edit and `ubiq maps --write`, and runs
`git merge-tree --write-tree main pr-B`:

| Generator | Files that A and B change | Files the acceptance commit changes | Result for B |
| --- | --- | --- | --- |
| today | record and README | record and README | conflict in README |
| without `Status`, `Decided`, `Built` | record and README | record | conflict in README |
| decided decisions only | record | record and README | clean; after B merges, `ubiq maps` has nothing to write |

## Consequences

- Open decision pull requests no longer conflict with each other or with the acceptance
  job in the README.
- Decisions 0027 and 0031, which are `proposed` on `main`, leave the list. They stay records
  in this folder with `status: proposed`, and the README says where to find proposals.
- A decision recorded already `accepted` in one pull request still adds a row, and it can
  conflict with another such pull request or an acceptance commit. Of decisions 0025 to
  0033 on `main`, one of eight landed that way (0029).
- The plan and goal lists (`ubiq-plans`, `ubiq-goals`) have the same pattern for new plans
  and goals. This decision does not change them.

## Plan steps

This step of [plan view-sync](../plans/view-sync.md) builds it, stacked on this decision's
pull request:

- `decision-list-decided-only`: the generator leaves proposed decisions out of the list,
  and the spec, the schema description, the decisions README, and the cited test follow.

## Open points

- Whether the propose section should still tell an agent to run `ubiq maps --write`. A
  proposal changes the plan's generated map, so the command is still needed, but not for
  the decision list.
