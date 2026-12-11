---
name: simplification-2
status: active
issue: 460
priority: P2
trunk: main
steps:
  record-index:
    issue: 437
    requires: []
    moved_from:
      plan: simplification
      step: record-index
      reason: split
      description: Its design is settled and plan simplification is done, so the step continues in this plan.
  unreferenced-symbols:
    issue: 440
    requires: [record-index]
    moved_from:
      plan: simplification
      step: unreferenced-symbols
      reason: split
      description: It counts references through the record index, so it moves with record-index.
  confirm-comments:
    requires: []
    branch: claude/modest-gates-uih2ig
    base: main
    pr: 459
    checks:
      - tests/test_sync.py::test_a_closed_issue_is_confirmed_only_from_its_fetched_comments
      - tests/test_sync.py::test_an_issue_closed_before_the_sync_gets_its_met_at_comment_once
      - tests/test_plan_records.py::test_reviewed_step_closes_only_its_issue_and_records_proof
---

# Simplify ubiq's internals, part 2

Plan [simplification](simplification.md) left two steps open for design: `record-index` and `unreferenced-symbols`. Their design is settled, so they move here, and plan `simplification` is done. Like that plan, a step gets `checks:` in the pull request that starts its work, which cites the tests that prove it. See [plan behavior](../github-sync.md#plan-behavior) for how each step syncs.

`unreferenced-symbols` starts after `record-index`, so it counts references through the same index.
`confirm-comments` is tracked by its pull request and has no issue, and it needs no other step first.

- `record-index`: One index replaces the two frontmatter parsers and their caches: `_read` and `_parse_once` in [schemas.py](../../src/ubiq/schemas.py), whose process-wide cache is keyed on the text, and `_read_fields` and `parse_frontmatter` in [records.py](../../src/ubiq/records.py), whose cache is keyed on the path and modification time. The index is the only way a command reads a record file. A command run creates one index and passes it explicitly; the index parses each file the first time it is asked for it and keeps the result for that run. No module-level cache remains. The index never raises: it returns a parse error as a result, with the one error type from `load-data-errors`. It rides on the build that every rule already receives. `check` and the sync accept an optional shared `index=`, and the test `tests/test_schemas.py::test_check_and_sync_parse_each_bound_file_once` counts the parses through one shared index, so each bound file is parsed once in total. [Decision 0017](../decisions/0017-one-record-index-per-run.md) records the design.
- `unreferenced-symbols`: A new warning reports each public symbol of a module under `symbols.coverage` that has no reference in code, tests, or a record. It counts references from all three. Entry points are exempt without a record: the scripts in `[project.scripts]`, the commands in the CLI command table, and plugin hooks. Any other symbol is exempt when its symbol record sets the optional field `unreferenced` to the reason. `form: entry-point` is not an exemption, because [decision 0009](../decisions/0009-function-forms.md) makes `form` say how a function is implemented, not who calls it. The warning runs alongside vulture. Widening `symbols.coverage` is out of scope.
- `confirm-comments`: After `bot-markers`, `_fact_confirm` in sync.py still reads a `bot_markers` key from each issue, and only tests set it. The proof comments come from `GitHub.with_comments`, which adds `ubiq_comments`, and `_proof_markers` keeps only the comments by `BOT`. Remove the `bot_markers` read, and make the tests feed `ubiq_comments`, so they still show that a person's comment with the proof marker does not confirm a step and the bot's comment does.
