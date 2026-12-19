---
name: simplification
status: done
issue: 373
priority: P2
steps:
  load-data-errors:
    issue: 375
    priority: P1
    requires: []
    branch: claude/simplification-load-data-errors
    base: claude/simplification-plan
    pr: 402
    checks:
      - tests/test_adoption.py::test_unreadable_schema_bound_record_is_e009_not_a_crash
      - tests/test_schemas.py::test_load_data_raises_one_error_type
  schema-file-walk:
    issue: 376
    requires: [load-data-errors]
    branch: claude/simplification-schema-file-walk
    base: claude/simplification-load-data-errors
    pr: 404
    checks:
      - tests/test_schemas.py::test_schema_files_yields_each_bound_file_with_its_data_frontmatter_and_annotations
      - tests/test_schemas.py::test_check_and_sync_parse_each_bound_file_once
    edits:
      - test: tests/test_schemas.py::test_check_and_sync_parse_each_bound_file_once
        why: "now passes the Index alone to desired_from_config, tracked_records, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
  record-kind-readers:
    issue: 377
    requires: [schema-file-walk]
    branch: claude/simplification-record-kind-readers
    base: claude/simplification-schema-file-walk
    pr: 405
    checks:
      - tests/test_record_kinds.py::test_every_record_reader_shares_the_schema_walk_parse
      - tests/test_record_kinds.py::test_every_record_kind_reports_an_unreadable_record_the_same_way
    edits:
      - test: tests/test_record_kinds.py::test_every_record_reader_shares_the_schema_walk_parse
        why: "now passes the Index alone to criterion_inventory, desired_from_config, tracked_kinds_and_records, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
      - test: tests/test_record_kinds.py::test_every_record_kind_reports_an_unreadable_record_the_same_way
        why: "now passes the Index alone to desired_from_config, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
  marked-blocks:
    requires: []
    checks:
      - tests/test_blocks.py::test_markers_inside_fenced_code_are_examples
      - tests/test_blocks.py::test_graph_and_related_markers_keep_their_spellings
      - tests/test_blocks.py::test_attribute_problems_make_a_block_unreadable
      - tests/test_blocks.py::test_a_block_needs_its_own_closing_marker
      - tests/test_blocks.py::test_check_reports_unreadable_unselectable_and_stale_blocks
      - tests/test_blocks.py::test_replace_rewrites_only_the_lines_between_the_markers
      - tests/test_mermaid.py::test_matching_block_is_clean_and_stale_block_warns_with_line
      - tests/test_mermaid.py::test_invalid_markers_warn_and_fenced_examples_are_skipped
      - tests/test_related.py::test_a_stale_related_view_names_the_view_and_declaration_and_passes_after_regeneration
      - tests/test_related.py::test_an_unreadable_view_is_reported
    issue: 378
    pr: 401
  dependency-loader:
    requires: []
    checks:
      - tests/test_dependencies.py::test_dirty_pinned_input_fails_check_and_query
    issue: 379
    pr: [400, 423, 431]
  diagnostic-shape:
    requires: []
    checks:
      - tests/test_ubiq.py::test_a_diagnostic_severity_is_the_policy_severity_type
      - tests/test_review.py::test_compare_and_check_report_a_diagnostic_in_one_json_form
      - tests/test_query.py::test_query_reports_the_schema_diagnostics_that_check_reports
    issue: 380
    pr: 403
  edge-field-kinds:
    requires: []
    checks:
      - tests/test_graph.py::test_edge_fields_map_each_field_to_its_kind
      - tests/test_graph.py::test_an_edge_field_declares_one_kind
      - tests/test_tracking.py::test_annotation_cannot_reuse_a_built_in_edge_kind
    issue: 381
    pr: 399
  build-namespace:
    requires: []
    checks:
      - tests/test_external_traversal.py::test_dependency_without_records_keeps_its_namespace
      - tests/test_external_review.py::test_transitive_pin_upgrade_reaches_local_caller
    issue: 382
    pr: 398
  file-helpers:
    issue: 434
    requires: []
    pr: 447
    checks:
      - tests/test_files.py::test_file_helpers_are_defined_in_files_and_not_in_build
      - tests/test_files.py::test_expand_and_close_docs_record_their_reasons_in_a_trace
    edits:
      - test: tests/test_files.py::test_expand_and_close_docs_record_their_reasons_in_a_trace
        why: "close_docs takes the Index alone; the ignored file now comes from the ubiq.yaml of the test repository instead of an argument; assertions unchanged (index-carries-config-cited)"
  glossary-module:
    issue: 435
    requires: [file-helpers]
    pr: 447
    checks:
      - tests/test_glossary.py::test_load_glossary_takes_only_the_configuration_and_the_namespace
      - tests/test_glossary.py::test_the_glossary_module_does_not_import_build
      - tests/test_glossary.py::test_each_loaded_record_takes_the_namespace
  dependency-load:
    issue: 436
    requires: [glossary-module]
    pr: 447
    checks:
      - tests/test_dependencies.py::test_load_dependency_returns_the_loaded_dependency_or_why_it_is_unavailable
      - tests/test_dependencies.py::test_an_unnamed_dependency_with_an_invalid_glossary_is_read_by_check_and_unavailable_to_query
      - tests/test_dependencies.py::test_build_does_not_import_query
  display-path:
    requires: []
    branch: claude/simplification-display-path
    base: claude/simplification-diagnostic-shape
    pr: 409
    checks:
      - tests/test_display_path.py::test_display_path_pins_current_output
      - tests/test_display_path.py::test_symbol_location_adds_line_only_when_given
  annotation-errors:
    priority: P1
    requires: []
    branch: claude/simplification-annotation-errors
    base: claude/simplification-schema-file-walk
    pr: 407
    checks:
      - tests/test_schemas.py::test_non_mapping_properties_is_a_schema_error_not_a_crash
  schema-cache:
    requires: []
    branch: claude/simplification-schema-cache
    base: claude/simplification-plan
    pr: 406
    checks:
      - tests/test_schema_cache.py::test_a_check_parses_each_schema_file_once
      - tests/test_schema_cache.py::test_an_edited_schema_is_read_again_by_the_next_check
      - tests/test_schema_cache.py::test_a_same_size_edit_made_right_after_a_check_is_still_seen
      - tests/test_schema_cache.py::test_a_caller_that_changes_a_loaded_schema_does_not_change_the_next_load
      - tests/test_schema_cache.py::test_a_check_loads_each_schema_location_once
    edits:
      - test: tests/test_schema_cache.py::test_a_caller_that_changes_a_loaded_schema_does_not_change_the_next_load
        why: "now passes the Index alone to load_schema, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
      - test: tests/test_schema_cache.py::test_a_check_loads_each_schema_location_once
        why: "now passes the Index alone to load_schema, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
  remaining-readers:
    requires: []
    branch: claude/simplification-remaining-readers
    base: claude/simplification-record-kind-readers
    pr: 408
    checks:
      - tests/test_support.py::test_support_and_feature_records_share_the_schema_walk_parse
      - tests/test_symbols.py::test_a_check_parses_each_symbol_sidecar_once
      - tests/test_symbols.py::test_a_sidecar_without_symbols_names_the_module_and_the_missing_key
      - tests/test_symbols.py::test_an_unparsable_sidecar_is_reported_with_the_module_and_the_parse_error
    edits:
      - test: tests/test_support.py::test_support_and_feature_records_share_the_schema_walk_parse
        why: "now passes the Index alone to check_support, with no root or configuration beside it (index-carries-config-cited); assertions unchanged"
  module-map:
    issue: 438
    requires: []
    pr: 447
    checks:
      - tests/test_module_map.py::test_the_committed_module_map_matches_the_imports
      - tests/test_module_map.py::test_a_new_import_makes_the_map_stale_until_it_is_regenerated
      - tests/test_module_map.py::test_imports_are_drawn_by_when_they_run
  bot-markers:
    issue: 439
    requires: []
    pr: 447
    checks:
      - tests/test_sync.py::test_github_has_no_unused_bot_markers_reader
      - tests/test_sync.py::test_proof_comments_are_paginated_and_only_bot_comments_count
  schema-table:
    issue: 441
    requires: []
    pr: 447
    checks:
      - tests/test_schema_diagram.py::test_table_lists_each_field_with_its_constraints_and_links
      - tests/test_schema_diagram.py::test_an_invalid_schema_never_prints_a_partial_table
---

# Simplify ubiq's internals

An architecture review found the same responsibilities implemented in several modules. Each step gives one responsibility one owner, and the first step fixes a crash found during the review. A step gets `checks:`, `status`, and `review` in the pull request that starts its work, which cites the tests that prove it, so no step is proved, and closed, before the work lands. See [plan behavior](../../github-sync.md#plan-behavior) for how each step syncs.

`schema-file-walk` starts after `load-data-errors`, and `record-kind-readers` starts after `schema-file-walk`. Their step issues are open, so the pull requests for those two steps set `requires` to name the step before each. `glossary-module` starts after `file-helpers`, and `dependency-load` starts after `glossary-module`; their issues are open, so their `requires` name the step before each. `display-path`, `annotation-errors`, `schema-cache`, and `remaining-readers` are tracked by their pull requests and have no issue. `record-index` and `unreferenced-symbols` moved to plan [simplification-2](../simplification-2.md), so this plan is done.

- `load-data-errors`: [schemas.py](../../../src/ubiq/schemas.py) `load_data` can raise five kinds of error, and its callers catch twelve different sets of them. The tuple `cycles.READ_ERRORS` and the tuple `decisions.LOAD_ERRORS` are the same, and each is defined separately. The review found a crash: with `sync` and `adoption` configured, a schema-bound frontmatter file with invalid YAML or a non-string key stops `ubiq check` with a traceback instead of reporting E009, because `tracked_records` in [sync.py](../../../src/ubiq/tracking/sync.py) catches only `ValueError` and `OSError`, and the adoption rule in [build.py](../../../src/ubiq/build.py) does not catch the rest. Make `load_data` raise one error type, and have each caller catch that type. A regression test shows E009 and no crash for this case.
- `schema-file-walk`: The loop that walks a schema binding's files and parses their frontmatter lives in `assess_schemas` in [schemas.py](../../../src/ubiq/schemas.py), and seven copies repeat it: two in [step_refs.py](../../../src/ubiq/step_refs.py), one in [cycles.py](../../../src/ubiq/cycles.py), `xref_refs` and `single_diagnostics` in schemas.py, and `tracked_records` and `_part_of_records` in sync.py. One `ubiq check` of this repository parses each goal and plan file about 16 times with two YAML loaders. Add one helper that yields each schema-bound file with its data, frontmatter text, and annotations, and make the seven copies use it.
- `record-kind-readers`: Goal, plan, feature, and decision records are read by separate functions, and each set has its own error handling. The readers are `load_goal`, `load_plan`, and `_load_feature` in sync.py, `load_decisions` in [decisions.py](../../../src/ubiq/decisions.py), `load_features` in [plan.py](../../../src/ubiq/plan.py), and two loops in `build` in build.py. Make these readers take the files that `schema-file-walk` loads, so every kind reads its files the same way. A single config section that declares each record kind once is out of scope; reconsider it after this step.
- `marked-blocks`: [mermaid.py](../../../src/ubiq/mermaid.py) and [related.py](../../../src/ubiq/related.py) each parse `<!-- ubiq:... -->` markers with nearly identical code for fence tracking, attribute parsing, the open and close search, and the stale-block check. Other generated blocks in [adoption.py](../../../src/ubiq/adoption.py), [decisions.py](../../../src/ubiq/decisions.py), [support_check.py](../../../src/ubiq/support_check.py), and the README sections in [scan.py](../../../src/ubiq/scan.py) and [readmes.py](../../../src/ubiq/readmes.py) each find and replace their own markers, in three marker styles. Add one module, `src/ubiq/blocks.py`, that parses and replaces marked blocks. It starts with the graph and related views, and the same pull request moves every other marker style onto it: the support table, the `:start` and `:end` markers for adoption and the README sections, and `ubiq-decisions`. Keep every existing marker spelling working.
- `dependency-loader`: `assemble_layout` in build.py and `_query_repositories` in [cli.py](../../../src/ubiq/cli.py) each load the repositories in `edges.external`, and each passes a different file list to `validate_checkout`. `ubiq check` leaves out historical docs and schema-declared inputs, while `ubiq query` leaves out README membership files. First add a test that shows whether a dirty pinned file fails both commands. Then add one function that loads a dependency and lists its pinned inputs for both commands.
- `diagnostic-shape`: `Diagnostic.severity` in [check.py](../../../src/ubiq/check.py) is a string, but the reference policies use the `Severity` enum in [kinds.py](../../../src/ubiq/kinds.py), and `at()` converts between the two. `_diagnostics_json` in cli.py and `finding` in [coverage.py](../../../src/ubiq/coverage.py) each turn diagnostics into JSON, in two different ways. [query.py](../../../src/ubiq/query.py) builds E005, E008, E009, and E010 as dictionaries from the same bindings that `check_schemas` turns into diagnostics. Use one severity type and one JSON form, and have query.py reuse the schema diagnostics.
- `edge-field-kinds`: `EdgeConfig` in [config.py](../../../src/ubiq/config.py) has three parallel tuples, `invoke_fields`, `route_fields`, and `reference_fields`. `_kind` in [graph.py](../../../src/ubiq/graph.py) checks each one, and config.py checks every pair of them for overlap. The built-in edge kinds are listed twice, as `KINDS` in graph.py and as `RESERVED` in [xref.py](../../../src/ubiq/xref.py). Replace the three tuples with one mapping from field to edge kind, and keep one list of built-in kinds.
- `build-namespace`: `build` in build.py receives a dependency's namespace but does not keep it. `Build.composition_path` and `_side` in cli.py recover it from the first record's `repository`, which is None for a dependency with no records. `Term.repository` is set in two places, in `build` and in `Repository.__post_init__` in graph.py. Make `Build` keep its namespace, set `Term.repository` in one place, and build the review side from the `Build`.
- `file-helpers`: Move `ScanTrace`, `_ignored`, `expand`, `close_docs`, and `installed` out of build.py into `src/ubiq/files.py`. The `display-path` step creates that module with `display_path` in it, and this step moves the rest of the helpers into the same module. The glossary has to leave build.py without an import cycle, and these helpers are what it shares with build.py. This step lands before `glossary-module`.
- `glossary-module`: Move `load_glossary` from build.py into a new `src/ubiq/glossary.py`, with `Config` and the namespace as its only inputs. Its callers are `build` and `assemble_layout` in build.py, and `cmd_query` and `_query_repositories` in cli.py. It lands after `file-helpers` and before `dependency-load`, so the dependency loader calls the glossary module and not build.py. `Config` stays one object loaded once, not per-section slices: the sections cross-validate, and the YAML parse is cheap.
- `dependency-load`: The step `dependency-loader` unified the list of pinned inputs, but `assemble_layout` in build.py (`ubiq check`) and `_query_repositories` in cli.py (`ubiq query`) still each load a dependency's config and glossary themselves. Their only real difference is policy: when a legacy unnamed dependency's glossary is invalid, `check` reports it as unread and continues, and `query` marks it unavailable. Add one loader that returns either a loaded dependency (config, glossary, and pinned inputs) or an unavailable result with a reason, and let each command decide how to report it. Move `declared_inputs` from [query.py](../../../src/ubiq/query.py) into [schemas.py](../../../src/ubiq/schemas.py) in the same step, because build.py should not import query.py.
- `display-path`: Five functions show a path relative to the root when it is inside the root: `display_path` in build.py, `_path` in query.py, `_display` in [coverage.py](../../../src/ubiq/coverage.py), `_display` in [symbols.py](../../../src/ubiq/symbols.py), and `Diagnostic.as_json` in [check.py](../../../src/ubiq/check.py). Add one helper, `display_path` in a new `src/ubiq/files.py`, and make the five use it.
- `annotation-errors`: `_annotations` in schemas.py raises an uncaught `AttributeError`, and `ubiq check` stops with a traceback, when a schema's `properties` value is not a mapping. Report that case as a schema error instead, and add a regression test.
- `schema-cache`: `ubiq check` loads a schema file again for every binding that uses it, so one check of this repository loads `primitives.json` about 181 times. Load each schema once per check and share the result. The same step checks each schema against the metaschema once per check. Today `_annotations` in schemas.py calls `Draft202012Validator.check_schema` again on a schema that `bound_schema` already checked, about 150 times in one check of this repository.
- `remaining-readers`: [support_check.py](../../../src/ubiq/support_check.py) and symbols.py still read their records with `load_data`. After `record-kind-readers`, make them read through `record_files` and `read_frontmatter`, so every record reader shares one path and one error type.
- `module-map`: A Mermaid flowchart shows the import hierarchy of the modules in `src/ubiq`: the core load path `config` to `glossary` to `records` and `schemas` to `build` to `rules`. A small `ast` script generates it from the Python imports, and CI compares the output to the committed diagram, so the diagram cannot drift from the code, as [record_maps.py](../../../src/ubiq/record_maps.py) keeps record maps in step with their records. Later it could become a `view=imports` on the `ubiq:graph` marker.
- `bot-markers`: Remove the dead `GitHub.bot_markers` in sync.py and its entry in `vulture_whitelist.py`. The whitelist comes from PR #410, which adds vulture to CI. Do this after the open pull requests that edit sync.py land.
- `schema-table`: `ubiq schema-diagram` ([cli.py](../../../src/ubiq/cli.py), [schema class diagrams](../../spec.md#schema-class-diagrams)) prints a Mermaid class diagram with field names and `x-ubiq-ref` links only. Add a table form, `--format table` or a sibling `schema-table` command, that prints one table per bound schema in `.ubiq/schemas/`. Each table has these columns: field, type, required, expected values (enum, const, or pattern), description, and links to (`x-ubiq-ref`). A later "used by" column, with record counts and the rules that read the field, waits for `record-index` in plan [simplification-2](../simplification-2.md). The table could also be a generated view behind a `<!-- ubiq:schema-table -->` marker in the docs.

## Step map

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. The links below the
diagram open the tracked steps and prerequisite plans. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=912b0975855e -->
```mermaid
flowchart LR
  accTitle: Which simplification steps wait on which?
  accDescr {
    simplification has 18 steps.
    No prerequisites: annotation-errors, bot-markers, build-namespace, dependency-loader, diagnostic-shape, display-path, edge-field-kinds, file-helpers, load-data-errors, marked-blocks, module-map, remaining-readers, schema-cache and schema-table.
    dependency-load waits on glossary-module.
    glossary-module waits on file-helpers.
    record-kind-readers waits on schema-file-walk.
    schema-file-walk waits on load-data-errors.
    Nothing waits on annotation-errors, bot-markers, build-namespace, dependency-load, dependency-loader, diagnostic-shape, display-path, edge-field-kinds, marked-blocks, module-map, record-kind-readers, remaining-readers, schema-cache and schema-table.
    Implemented by pull requests: annotation-errors (#407), bot-markers (#447), build-namespace (#398), dependency-load (#447), dependency-loader (#400), dependency-loader (#423), dependency-loader (#431), diagnostic-shape (#403), display-path (#409), edge-field-kinds (#399), file-helpers (#447), glossary-module (#447), load-data-errors (#402), marked-blocks (#401), module-map (#447), record-kind-readers (#405), remaining-readers (#408), schema-cache (#406), schema-file-walk (#404) and schema-table (#447).
  }
  step_1["annotation-errors"]
  step_2["bot-markers (#35;439)"]
  step_3["build-namespace (#35;382)"]
  step_4["dependency-load (#35;436)"]
  step_5["dependency-loader (#35;379)"]
  step_6["diagnostic-shape (#35;380)"]
  step_7["display-path"]
  step_8["edge-field-kinds (#35;381)"]
  step_9["file-helpers (#35;434)"]
  step_10["glossary-module (#35;435)"]
  step_11["load-data-errors (#35;375)"]
  step_12["marked-blocks (#35;378)"]
  step_13["module-map (#35;438)"]
  step_14["record-kind-readers (#35;377)"]
  step_15["remaining-readers"]
  step_16["schema-cache"]
  step_17["schema-file-walk (#35;376)"]
  step_18["schema-table (#35;441)"]
  pr_407["Pull request #35;407"]
  pr_447["Pull request #35;447"]
  pr_398["Pull request #35;398"]
  pr_400["Pull request #35;400"]
  pr_423["Pull request #35;423"]
  pr_431["Pull request #35;431"]
  pr_403["Pull request #35;403"]
  pr_409["Pull request #35;409"]
  pr_399["Pull request #35;399"]
  pr_402["Pull request #35;402"]
  pr_401["Pull request #35;401"]
  pr_405["Pull request #35;405"]
  pr_408["Pull request #35;408"]
  pr_406["Pull request #35;406"]
  pr_404["Pull request #35;404"]
  step_10 --> step_4
  step_9 --> step_10
  step_17 --> step_14
  step_11 --> step_17
  step_1 -->|implemented by| pr_407
  step_2 -->|implemented by| pr_447
  step_3 -->|implemented by| pr_398
  step_4 -->|implemented by| pr_447
  step_5 -->|implemented by| pr_400
  step_5 -->|implemented by| pr_423
  step_5 -->|implemented by| pr_431
  step_6 -->|implemented by| pr_403
  step_7 -->|implemented by| pr_409
  step_8 -->|implemented by| pr_399
  step_9 -->|implemented by| pr_447
  step_10 -->|implemented by| pr_447
  step_11 -->|implemented by| pr_402
  step_12 -->|implemented by| pr_401
  step_13 -->|implemented by| pr_447
  step_14 -->|implemented by| pr_405
  step_15 -->|implemented by| pr_408
  step_16 -->|implemented by| pr_406
  step_17 -->|implemented by| pr_404
  step_18 -->|implemented by| pr_447
  click step_2 "https://github.com/Ltilak13/ubiq/issues/439"
  click step_3 "https://github.com/Ltilak13/ubiq/issues/382"
  click step_4 "https://github.com/Ltilak13/ubiq/issues/436"
  click step_5 "https://github.com/Ltilak13/ubiq/issues/379"
  click step_6 "https://github.com/Ltilak13/ubiq/issues/380"
  click step_8 "https://github.com/Ltilak13/ubiq/issues/381"
  click step_9 "https://github.com/Ltilak13/ubiq/issues/434"
  click step_10 "https://github.com/Ltilak13/ubiq/issues/435"
  click step_11 "https://github.com/Ltilak13/ubiq/issues/375"
  click step_12 "https://github.com/Ltilak13/ubiq/issues/378"
  click step_13 "https://github.com/Ltilak13/ubiq/issues/438"
  click step_14 "https://github.com/Ltilak13/ubiq/issues/377"
  click step_17 "https://github.com/Ltilak13/ubiq/issues/376"
  click step_18 "https://github.com/Ltilak13/ubiq/issues/441"
  click pr_407 "https://github.com/Ltilak13/ubiq/pull/407"
  click pr_447 "https://github.com/Ltilak13/ubiq/pull/447"
  click pr_398 "https://github.com/Ltilak13/ubiq/pull/398"
  click pr_400 "https://github.com/Ltilak13/ubiq/pull/400"
  click pr_423 "https://github.com/Ltilak13/ubiq/pull/423"
  click pr_431 "https://github.com/Ltilak13/ubiq/pull/431"
  click pr_403 "https://github.com/Ltilak13/ubiq/pull/403"
  click pr_409 "https://github.com/Ltilak13/ubiq/pull/409"
  click pr_399 "https://github.com/Ltilak13/ubiq/pull/399"
  click pr_402 "https://github.com/Ltilak13/ubiq/pull/402"
  click pr_401 "https://github.com/Ltilak13/ubiq/pull/401"
  click pr_405 "https://github.com/Ltilak13/ubiq/pull/405"
  click pr_408 "https://github.com/Ltilak13/ubiq/pull/408"
  click pr_406 "https://github.com/Ltilak13/ubiq/pull/406"
  click pr_404 "https://github.com/Ltilak13/ubiq/pull/404"
```

**Open the records**

- [bot-markers (#439)](https://github.com/Ltilak13/ubiq/issues/439)
- [build-namespace (#382)](https://github.com/Ltilak13/ubiq/issues/382)
- [dependency-load (#436)](https://github.com/Ltilak13/ubiq/issues/436)
- [dependency-loader (#379)](https://github.com/Ltilak13/ubiq/issues/379)
- [diagnostic-shape (#380)](https://github.com/Ltilak13/ubiq/issues/380)
- [edge-field-kinds (#381)](https://github.com/Ltilak13/ubiq/issues/381)
- [file-helpers (#434)](https://github.com/Ltilak13/ubiq/issues/434)
- [glossary-module (#435)](https://github.com/Ltilak13/ubiq/issues/435)
- [load-data-errors (#375)](https://github.com/Ltilak13/ubiq/issues/375)
- [marked-blocks (#378)](https://github.com/Ltilak13/ubiq/issues/378)
- [module-map (#438)](https://github.com/Ltilak13/ubiq/issues/438)
- [record-kind-readers (#377)](https://github.com/Ltilak13/ubiq/issues/377)
- [schema-file-walk (#376)](https://github.com/Ltilak13/ubiq/issues/376)
- [schema-table (#441)](https://github.com/Ltilak13/ubiq/issues/441)
- [Pull request #407](https://github.com/Ltilak13/ubiq/pull/407)
- [Pull request #447](https://github.com/Ltilak13/ubiq/pull/447)
- [Pull request #398](https://github.com/Ltilak13/ubiq/pull/398)
- [Pull request #400](https://github.com/Ltilak13/ubiq/pull/400)
- [Pull request #423](https://github.com/Ltilak13/ubiq/pull/423)
- [Pull request #431](https://github.com/Ltilak13/ubiq/pull/431)
- [Pull request #403](https://github.com/Ltilak13/ubiq/pull/403)
- [Pull request #409](https://github.com/Ltilak13/ubiq/pull/409)
- [Pull request #399](https://github.com/Ltilak13/ubiq/pull/399)
- [Pull request #402](https://github.com/Ltilak13/ubiq/pull/402)
- [Pull request #401](https://github.com/Ltilak13/ubiq/pull/401)
- [Pull request #405](https://github.com/Ltilak13/ubiq/pull/405)
- [Pull request #408](https://github.com/Ltilak13/ubiq/pull/408)
- [Pull request #406](https://github.com/Ltilak13/ubiq/pull/406)
- [Pull request #404](https://github.com/Ltilak13/ubiq/pull/404)
<!-- /ubiq:map -->

</details>
