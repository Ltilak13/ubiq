---
name: simplification
status: active
issue: 373
priority: P2
trunk: main
steps:
  load-data-errors:
    priority: P1
    requires: []
    branch: claude/simplification-load-data-errors
    base: main
    pr: 402
    checks:
      - tests/test_adoption.py::test_unreadable_schema_bound_record_is_e009_not_a_crash
      - tests/test_schemas.py::test_load_data_raises_one_error_type
  schema-file-walk:
    requires: [load-data-errors]
    branch: claude/simplification-schema-file-walk
    base: claude/simplification-load-data-errors
    pr: 404
    checks:
      - tests/test_schemas.py::test_schema_files_yields_each_bound_file_with_its_data_frontmatter_and_annotations
      - tests/test_schemas.py::test_check_and_sync_parse_each_bound_file_once
  record-kind-readers:
    requires: [schema-file-walk]
    branch: claude/simplification-record-kind-readers
    base: claude/simplification-schema-file-walk
    pr: 405
    checks:
      - tests/test_record_kinds.py::test_every_record_reader_shares_the_schema_walk_parse
      - tests/test_record_kinds.py::test_every_record_kind_reports_an_unreadable_record_the_same_way
  marked-blocks:
    requires: []
  dependency-loader:
    requires: []
  diagnostic-shape:
    requires: []
  edge-field-kinds:
    requires: []
  build-namespace:
    requires: []
---

# Simplify ubiq's internals

An architecture review found the same responsibilities implemented in several modules. Each step gives one responsibility one owner, and the first step fixes a crash found during the review. A step carries no `checks:`, `status`, or `review` until the pull request that starts its work cites the tests that prove it, so no step is proved, and closed, before the work lands. See [plan behavior](../github-sync.md#plan-behavior) for how each step syncs.

`schema-file-walk` starts after `load-data-errors`, and `record-kind-readers` starts after `schema-file-walk`. Their `requires` stay empty until the sync opens the step issues, because a `requires` on a step that has no issue yet is drift.

- `load-data-errors`: [schemas.py](../../src/ubiq/schemas.py) `load_data` can raise five kinds of error, and its callers catch twelve different sets of them. The tuple `cycles.READ_ERRORS` and the tuple `decisions.LOAD_ERRORS` are the same, and each is defined separately. The review found a crash: with `sync` and `adoption` configured, a schema-bound frontmatter file with invalid YAML or a non-string key stops `ubiq check` with a traceback instead of reporting E009, because `tracked_records` in [sync.py](../../src/ubiq/sync.py) catches only `ValueError` and `OSError`, and the adoption rule in [build.py](../../src/ubiq/build.py) does not catch the rest. Make `load_data` raise one error type, and have each caller catch that type. A regression test shows E009 and no crash for this case.
- `schema-file-walk`: The loop that walks a schema binding's files and parses their frontmatter lives in `assess_schemas` in [schemas.py](../../src/ubiq/schemas.py), and seven copies repeat it: two in [step_refs.py](../../src/ubiq/step_refs.py), one in [cycles.py](../../src/ubiq/cycles.py), `xref_refs` and `single_diagnostics` in schemas.py, and `tracked_records` and `_part_of_records` in sync.py. One `ubiq check` of this repository parses each goal and plan file about 16 times with two YAML loaders. Add one helper that yields each schema-bound file with its data, frontmatter text, and annotations, and make the seven copies use it.
- `record-kind-readers`: Goal, plan, feature, and decision records are read by separate functions, and each set has its own error handling. The readers are `load_goal`, `load_plan`, and `_load_feature` in sync.py, `load_decisions` in [decisions.py](../../src/ubiq/decisions.py), `load_features` in [plan.py](../../src/ubiq/plan.py), and two loops in `build` in build.py. Make these readers take the files that `schema-file-walk` loads, so every kind reads its files the same way. A single config section that declares each record kind once is out of scope; reconsider it after this step.
- `marked-blocks`: [mermaid.py](../../src/ubiq/mermaid.py) and [related.py](../../src/ubiq/related.py) each parse `<!-- ubiq:... -->` markers with nearly identical code for fence tracking, attribute parsing, the open and close search, and the stale-block check. Other generated blocks in [adoption.py](../../src/ubiq/adoption.py), [decisions.py](../../src/ubiq/decisions.py), [support_check.py](../../src/ubiq/support_check.py), and the README sections in [scan.py](../../src/ubiq/scan.py) and [readmes.py](../../src/ubiq/readmes.py) each find and replace their own markers, in three marker styles. Add one module that parses and replaces marked blocks, starting with the graph and related views, and keep every existing marker spelling working.
- `dependency-loader`: `assemble_layout` in build.py and `_query_repositories` in [cli.py](../../src/ubiq/cli.py) each load the repositories in `edges.external`, and each passes a different file list to `validate_checkout`. `ubiq check` leaves out historical docs and schema-declared inputs, while `ubiq query` leaves out README membership files. First add a test that shows whether a dirty pinned file fails both commands. Then add one function that loads a dependency and lists its pinned inputs for both commands.
- `diagnostic-shape`: `Diagnostic.severity` in [check.py](../../src/ubiq/check.py) is a string, but the reference policies use the `Severity` enum in [kinds.py](../../src/ubiq/kinds.py), and `at()` converts between the two. `_diagnostics_json` in cli.py and `finding` in [coverage.py](../../src/ubiq/coverage.py) each turn diagnostics into JSON, in two different ways. [query.py](../../src/ubiq/query.py) builds E005, E008, E009, and E010 as dictionaries from the same bindings that `check_schemas` turns into diagnostics. Use one severity type and one JSON form, and have query.py reuse the schema diagnostics.
- `edge-field-kinds`: `EdgeConfig` in [config.py](../../src/ubiq/config.py) has three parallel tuples, `invoke_fields`, `route_fields`, and `reference_fields`. `_kind` in [graph.py](../../src/ubiq/graph.py) checks each one, and config.py checks every pair of them for overlap. The built-in edge kinds are listed twice, as `KINDS` in graph.py and as `RESERVED` in [xref.py](../../src/ubiq/xref.py). Replace the three tuples with one mapping from field to edge kind, and keep one list of built-in kinds.
- `build-namespace`: `build` in build.py receives a dependency's namespace but does not keep it. `Build.composition_path` and `_side` in cli.py recover it from the first record's `repository`, which is None for a dependency with no records. `Term.repository` is set in two places, in `build` and in `Repository.__post_init__` in graph.py. Make `Build` keep its namespace, set `Term.repository` in one place, and build the review side from the `Build`.
