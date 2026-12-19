---
name: grouped-checks
question: 829
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-18
by: proposed in a Claude Code session on 2026-12-18, for step grouped-checks of plan checked-evidence
built: false
options: [keep one full node id per entry, make checks a mapping from test file to test names, let an entry of checks be a node id or a group of tests in one file, let an entry of checks be a group of tests in one file or a formal citation]
outcome:
  - "An entry of `checks:` is a group or a formal citation. A group is a mapping with exactly one key, the path of a pytest file, whose value is a list of the tests in that file, each `test` or `Class::test`. A pytest test is cited only in the group of its file: the schema rejects a node id `PATH::NAME` written as a string entry, and `ubiq check` reports it as E020 with the group to write instead."
  - "A group means the node ids `PATH::NAME` for each of its names, in the order listed, at the place of the group in `checks:`. Every reader of `checks:` sees those node ids, so outcomes, the proof text, E020, the base gate, and issue bodies are the same as for the same tests written in full."
  - "A formal citation (`CHECKER:PATH#NAME`, [decision 0030](0030-evidence-citations.md)) is the only string entry. A group key must end in `.py`."
  - "`ubiq check` reports E020 when a record cites the same node id twice, in one group or across groups."
  - "`ubiq check` reports E020 when one `checks:` list has two groups for the same test file, so each file's tests are one group. Two records may cite the same file."
  - "`edits:` entries keep the full node id in `test`, because each entry names one test."
  - "Every record in this repository moves to groups in the pull request that builds the decision, one group per test file, each written as a block list with one test name per line, even a group of one. A repository that cites node ids as strings fails `ubiq check` until it rewrites them as groups."
---

# Cite many tests in one file without repeating the path

## The question

A record proves itself with the tests it cites in `checks:`
([cited tests](../github-sync.md#cited-tests)). Each entry is a full pytest node id, so a
record that cites five tests in one file writes the file path five times. On `main`, 239 goal
criteria, plan steps, and features cite 831 node ids, but only 277 distinct (record, file)
pairs: on average each path is written three times. Plan `simplification-2` cites more than
170 node ids. The repetition makes a list hard to read and to review. The test names say what is
proved, and on every line they come after the same path, which can push them past the edge
of a diff view.

## Options

- **Keep one full node id per entry.** Nothing changes. Each entry is easy to copy into a
  pytest command, but the path repeats, and a reviewer reads the path again on every line.
- **Make `checks:` a mapping from test file to test names.** The shortest form. It changes the
  type of the field, so every record on `main` fails until it is rewritten, and a formal
  citation has no natural key: `tla:specs/claim.tla` would be a key that is not a test file.
  The order of entries across files is also lost to readers that sort keys.
- **Let an entry be a node id or a group of tests in one file.** Existing records stay valid,
  but one test has two spellings. Records drift between them, a single test written in full
  repeats the path that groups remove, and a reader has to look for a file's tests in both
  forms.
- **Let an entry be a group of tests in one file or a formal citation.** This is the outcome.
  A pytest test has one spelling, a formal citation stays a string, and the order of
  `checks:` is kept. Every record that cites a test as a string has to be rewritten, in this
  repository and in any other that uses ubiq.

## What changes

```yaml
checks:
  - tests/test_moves.py:
      - test_a_step_moved_from_another_plan_passes
      - test_moved_from_an_unknown_plan_is_e006
  - tests/test_advances.py:
      - test_a_missing_goal_is_e006_at_the_goal_field
  - tests/test_classes.py:
      - TestThing::test_one
  - tla:specs/claim.tla#NoDoubleClaim
```

The tracking schema accepts a group or a formal citation as an entry, and rejects a string
that is a pytest node id. The pull request that builds the decision
rewrites every record in this repository so the tests of one file are one group, in the
order the file first appears, and E020 reports a file that a second entry of the same list
names again. A test that is the only one cited from its file is a group of one.

The records write every group as a block list, one test name per line, even a group of one.
A flow list such as `[test_a, test_b]` puts several names of 50 to 90 characters on one
line, which a diff view cuts off as it did the repeated path, and adding or removing one test
rewrites the whole line, so the reviewer and git both see a change to every name on it. In a
block list each name is its own line: a test added to a group, even to a group of one, is one
added line, and E020 and the edit gate point at the line of that name. [proof.py](../../src/ubiq/proof.py) expands
groups in the one function that reads `checks:`, and the readers that read the field directly
use that function. E020 names the full node id and points at the line of the test name inside
the group.

Because the expansion happens once, the results file, the base gate
([cited_checks_fail_on_base.py](../../scripts/cited_checks_fail_on_base.py)), the edit gate
([cited_test_edits.py](../../scripts/cited_test_edits.py)), and the generated issue bodies see
the same node ids for a group as for the full form did. Rewriting a record from strings to
groups cites no new test, so neither gate reports it.

## What this does not settle

- **Open stacks and other repositories.** The bulk rewrite conflicts with open pull requests
  that edit the same `checks:` lists, and a repository that upgrades ubiq must rewrite its
  string node ids. E020 names the group to write for each, so the fix is mechanical.
- **Grouping by class.** A group key is a file. `Class::test` names a test in a class inside
  the group; a class key is not added until a record needs it.
