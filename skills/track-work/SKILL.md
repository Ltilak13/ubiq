---
name: track-work
description: Add, schedule, or finish work in a repository whose issues ubiq mirrors from records, writing each criterion's proof before the work so CI proves and closes it.
disable-model-invocation: true
---

# Track work

Work is a record. An issue is a view of it: `ubiq sync github` opens, comments on, and
closes issues from the records on the default branch. Never open, close, or label an
issue by hand; change the record.

Run `python3 -m ubiq.cli` if `ubiq` is not on `PATH`.

## 1. Pick the record

| Work | Record |
| --- | --- |
| An outcome to prove | A criterion in an existing goal |
| A step toward a criterion | A step in a plan, with `requires` for the steps it waits on |
| A capability | A feature record (`status: planned` until it is proved) |
| An answer to an open question | A decision that names the issue it answers in `question` |

For a record that is a new file (a feature, a decision, a plan), run `ubiq new PATH`.
It writes the required fields of the schema bound to that path and lists the values to
fill in. For a criterion or a step inside an existing record, copy the fields from a
neighboring one. `ubiq check` names a missing field. The repository's own instructions may limit new goals or open pull requests; follow
them.

## 2. Write the proof first

Every acceptance criterion becomes something a run decides, before the work starts:

1. Write a test for the criterion and cite it in the record's `checks:` in the group of its
   file: the key `tests/test_x.py:` with a block list of test names under it, one name per line,
   even for one test, and one group per file. A group stands for the pytest node id of each
   name (`tests/test_x.py::test_a`). A formal check is cited as `CHECKER:PATH#NAME`, such as
   `tla:specs/claim.tla#NoDoubleClaim`. A behavior described in prose can instead be a
   Gherkin scenario tagged with the record (`scenario: true`).
2. Run `ubiq check`. E020 means a citation names no test, or names a formal check whose file
   is missing or defines nothing of that name; fix the citation, not the check.
3. Run the cited tests. They fail: the work is not done yet.

Make the criterion decidable instead of judging it:

- Test behavior, not data. When a change is only frontmatter, its schema is the test;
  cite the test that runs the check, not one that restates the YAML.
- A claim about process ("CI checks drift nightly") is tested like code: assert the
  workflow's trigger and run its job's script with a stub.
- A claim about a document ("the documented command works") runs the command the
  document shows, so the test follows the document when it changes.
- Rewrite a criterion that no test can decide until one can.

Only a judgment that stays a judgment keeps the hand route: `status: done` (or `shipped`,
or `assessment: met`) with a `review` whose `untestable` says why no test can prove it.
`ubiq check` reports W014 for a review without that reason.

## 3. Do the work

Make the cited tests pass. Keep the record's `checks:` pointed at tests that state the
criterion; renaming a test means updating its citation in the same change.

## 4. Open the pull request

When the work waits on an answer only the owner can give, propose the decision in its own
pull request and stack the work on it, one pull request per step, instead of waiting.
Follow the repository's rule for how the owner accepts a decision and how its stack is
held until then.

Write `Refs #n` for each tracked issue. A closing keyword on an unmet criterion's own
issue, or on an unproved plan step's issue, fails the sync check. The pull request's sync preview shows what merging will
change; it never fails the check.

## 5. Let the run close it

On the default branch, the sync runs the scenarios and every cited test, then closes the
issue with a comment that names the commit and the tests. A cited test that fails after
the issue closed opens a `Regression:` issue. A test that was skipped or did not run
withholds the close.

Done when: the record cites the tests that prove it, they pass on the default branch,
and the sync closed its issue without anyone touching it.

## Commands

```sh
ubiq new PATH                                # a stub record from the schema bound to PATH
ubiq check                                   # E020: a cited test or formal check that does not exist
python3 -m pytest <cited node ids>           # the proof, locally
ubiq sync github --dry-run --results FILE    # what the sync would do with a run's results
```

When ubiq's own checks fail while you add work, route the repair to
[maintain-ubiq](../maintain-ubiq/SKILL.md).
