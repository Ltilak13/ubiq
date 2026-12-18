---
name: testable-criteria
question: 829
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-18
by: proposed in a Claude Code session on 2026-12-18, for step testable-criteria of plan checked-evidence
built: false
options: [keep the hand-set assessment as an equal form, require cited tests for every criterion, lock the assessment field to the owner, give a hand-set criterion the reason that no test can decide it]
outcome:
  - "A goal criterion that tests or scenarios can decide is proved by `checks:` or `scenario: true`, as a plan step is. It stores no `assessment`, and the sync closes its issue when the tests pass on `main`."
  - "A criterion with `assessment: partial` or `assessment: met` states why no test or scenario can decide it, in an `untestable` field of the criterion. `ubiq check` fails a `partial` or `met` criterion that lacks it."
  - "`unassessed` and `deferred` need no reason. A criterion that no one has assessed, or that the owner does not schedule, makes no claim to test."
  - "A criterion that has a testable part and a part that needs judgment is split into two criteria with new labels, and each part takes its own form. The old label is kept as the testable part."
  - "No check or lock stops an agent from changing `assessment`. The pull request that changes it is the review, and only the owner's merge signs a `met` review ([decision 0025](0025-decision-first-stack.md))."
  - "The step that builds this changes the goal schema, the goals README, and W014 for goal criteria, and moves or gives a reason to each of the 15 `partial` criteria on `main` in the same pull request."
---

# Prove testable goal criteria with tests

## The question

Pull request #874 sets criterion AC1 of the
[quick-adoption goal](../goals/quick-adoption-goal.md) to `partial` by hand. It cites a test
for each clause of the criterion: the term taken from the file name, the catalogs, coverage
exclusions and install list derived from globs, and the two-file budget for adding a skill.
Its `gap` names nothing that those tests leave open. It says only that the criterion stays
`partial` until the owner records a review. So the owner asked why the status does not
change by itself on merge, and whether a rule should keep the field from changing.

The sync never writes `assessment`. For a criterion that stores one, the
[goals README](../goals/README.md) says that frontmatter owns it, so the value changes only
when a pull request changes it. A criterion that cites `checks:` or sets `scenario: true`
stores no assessment: the sync closes its issue exactly when its tests pass on `main`
([cited tests](../github-sync.md#cited-tests)). The README already prefers that form, but
nothing requires it.

On `main` today, goal criteria take these forms:

| Form | Criteria |
| --- | --- |
| `scenario: true` | 41 |
| `checks:` | 12 |
| `unassessed` | 40 |
| `partial` | 15 |
| `deferred` | 14 |
| `assessed_in` | 3 |

No criterion is `met`. W014 already warns when a `met` criterion has a `review` with no
`review.untestable`, as it does for a plan step. A `partial` criterion has no review, so
nothing asks it why a test cannot decide it.

## Options

- **Keep the hand-set assessment as an equal form.** This changes nothing. A criterion that tests
  decide can still wait for a review that adds no information, as AC1 does in #874.
- **Require cited tests for every criterion.** Some criteria need judgment. AC4 of the
  quick-adoption goal asks that the README's first sentence say what ubiq does: a test can
  count the sentences, not judge what one says. Some wait on something outside the
  repository. AC3 waits on the first release to PyPI, and a test of it would pass or fail with
  the network, not with the code. `partial` and `deferred` also mean something that a pass or
  a fail cannot say.
- **Lock the assessment field to the owner.** A check or a code owner rule could reject a change
  to `assessment` by anyone else. The pull request that changes the field is already where the
  owner reviews it, and an agent already cannot sign a `met` review. A lock would block the
  useful edits, such as `unassessed` to `partial` with cited evidence, and would not stop a
  testable criterion from being hand-assessed.
- **Give a hand-set criterion the reason that no test can decide it.** This is the outcome. It
  mirrors the rule for plan steps, where only a step that no test can prove keeps manual
  proof, and says why in `untestable`. A criterion that cites a test for each clause has no
  honest reason to give, so it moves to `checks:`. The reason is text, so a person reviews it
  in the pull request, as a person reviews a `gap` today.

## What changes

The goal schema gives a criterion an `untestable` field, a non-blank text, and requires it when
`assessment` is `partial` or `met`. W014 for a goal criterion reads the criterion's field
instead of `review.untestable`, so a `met` criterion states the reason once. The goals README
describes the field beside `gap`: `gap` says what the cited evidence does not establish, and
`untestable` says why no test can establish it.

The step that builds this does the move for the 15 `partial` criteria in the same pull
request, so `main` never fails. Each one gets `checks:` with the tests it cites, a reason in
`untestable`, or a split into two criteria. AC1 of the quick-adoption goal is the first case:
its six cited tests become its `checks:`, and #874 closes in favor of that pull request.

## What this does not settle

- **Plan steps.** A plan step keeps its reason in `review.untestable`, because a step has no
  `partial` state and always has a review when it is proved by hand. Moving that field to the
  step would make the two forms match, at the cost of a schema change to every reviewed step.
  W014 stays a warning for a plan step.
- **Which criteria are testable.** No check decides that a criterion could be tested. The
  `untestable` text is the claim, and the owner judges it in the pull request that adds it.
