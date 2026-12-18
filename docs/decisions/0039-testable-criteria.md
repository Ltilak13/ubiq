---
name: testable-criteria
question: 829
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-18
by: proposed in a Claude Code session on 2026-12-18, for step testable-criteria of plan checked-evidence
built: false
options: [keep the hand-set assessment as an equal form, require cited tests for every criterion, lock the assessment field to the owner, require one reason that no test can decide a hand-set criterion, make the reason optional on a partial criterion, require a partial criterion to say whether it needs judgment or tests not yet built, let only a test moved from support past the base gate]
outcome:
  - "A goal criterion that tests or scenarios can decide is proved by `checks:` or `scenario: true`, as a plan step is. It stores no `assessment`, and the sync closes its issue when the tests pass on `main`."
  - "A criterion with `assessment: partial` sets exactly one of two fields. `untestable` says why no test or scenario can decide some part of it: the part needs judgment, or depends on something outside the repository. `missing_checks` names the tests that would decide it and are not built yet. `ubiq check` fails a `partial` criterion that sets neither or both."
  - "A criterion with `assessment: met` sets `untestable`, and `ubiq check` fails one that lacks it. A `met` criterion cannot set `missing_checks`."
  - "A `partial` criterion whose only gap is a review fits neither field, so it moves to `checks:`. A criterion with `missing_checks` moves to `checks:` when those tests are built."
  - "`unassessed` and `deferred` need no reason. A criterion that no one has assessed, or that the owner does not schedule, makes no claim to test."
  - "A criterion that has a testable part and a part that needs judgment may be split into two criteria. The testable part keeps the old label, and the other part takes the next free label."
  - "A goal criterion may newly cite in `checks:` a test that already passes on the base. A goal criterion records the state of the repository, not new work, so the gate's purpose, that a pull request's cited test proves that pull request's own work, does not apply to it. `scripts/cited_checks_fail_on_base.py` keeps failing a plan step or a feature that newly cites a test that passes on the base."
  - "No check or lock stops an agent from changing `assessment`. The pull request that changes it is the review, and only the owner's merge signs a `met` review ([decision 0025](0025-decision-first-stack.md))."
  - "Step `moved-citations` changes the gate. Step `criterion-untestable-reason` then changes the goal schema, the goals README, and W014 for goal criteria, and moves or gives a reason to each of the 15 `partial` criteria on `main` in the same pull request."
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
- **Require one reason that no test can decide a hand-set criterion.** This mirrors the rule for
  plan steps, where only a step that no test can prove keeps manual proof, and says why in
  `untestable`. It is wrong for three of the 15 `partial` criteria. Tests could decide
  human-agent-readability AC10 and no-code-spec AC1 and AC3, but those tests wait on work that is
  not built (#173, #63, and a home for behavior in a record). The field would then mean two
  things: that the criterion needs judgment, and that it needs work first.
- **Let only a test moved from `support` past the base gate.** This was the first form of
  `moved-citations`. It is too narrow: a criterion with no `support`, such as AC1, can reach
  `checks:` only through two pull requests, one that adds `support` and one that moves it,
  and the first records a claim that the second replaces.
- **Make the reason optional on a `partial` criterion.** Each field keeps one meaning, but
  `ubiq check` no longer catches a `partial` criterion whose only gap is a review, which is the
  case of #874. Only the reviewer of each pull request would catch it.
- **Require a `partial` criterion to say whether it needs judgment or tests not yet built.**
  This is the outcome. `untestable` and `missing_checks` each keep one meaning, and a criterion
  that waits only on a review has no honest value for either, so it moves to `checks:`. The
  check tests only that one field is present. Whether its text is true is the owner's judgment
  in the pull request that adds it, as a `gap` is today.

## What changes

The goal schema gives a criterion two non-blank text fields, `untestable` and `missing_checks`.
A `partial` criterion sets exactly one of them, and a `met` criterion sets `untestable`. W014
for a goal criterion reads the criterion's `untestable` instead of `review.untestable`, so a
`met` criterion states the reason once. The goals README describes the fields beside `gap`:
`gap` says what the cited evidence does not establish, and the field says why tests do not
establish it yet.

The CI gate [cited_checks_fail_on_base.py](../../scripts/cited_checks_fail_on_base.py) fails a
pull request that newly cites a test in `checks:` when the test already passes on the base,
because such a test proves nothing about the change. That is right for a plan step or a feature,
which a pull request builds, and it blocks this move: a goal criterion whose work landed earlier
cites tests that already pass. A goal criterion records the state of the repository, not new
work, so the gate's purpose does not apply to it, and the gate lets a goal criterion cite any
test that passes on the base. Plan steps and features keep the strict gate. Step
`moved-citations` makes this change in its own pull request, below the step that moves the
criteria.

Step `criterion-untestable-reason` does the move for the 15 `partial` criteria in the same
pull request, so `main` never fails. Each one gets `checks:` with the tests it cites, a reason
in `untestable` or `missing_checks`, or a split into two criteria. Quick-adoption AC5 and
work-tracking AC4 and AC6 cite a test for each clause and wait only on a review, so they move
to `checks:`.

AC1 of the quick-adoption goal, the case of #874, is not among the 15: on `main` it is
`unassessed` and cites no support. Because the gate lets a goal criterion cite a test that
already passes, a later pull request gives AC1 `checks:` for each clause directly, with no
step in `support` first. The owner closed #874 for that reason: a hand-set `partial` was
the wrong form for a criterion that tests decide.

## What this does not settle

- **Plan steps.** A plan step keeps its reason in `review.untestable`, because a step has no
  `partial` state and always has a review when it is proved by hand. Moving that field to the
  step would make the two forms match, at the cost of a schema change to every reviewed step.
  W014 stays a warning for a plan step.
- **Which criteria are testable.** No check decides that a criterion could be tested. The
  `untestable` or `missing_checks` text is the claim, and the owner judges it in the pull
  request that adds it.
