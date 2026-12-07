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
    base: claude/simplification-plan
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
    checks:
      - tests/test_blocks.py::test_markers_inside_fenced_code_are_examples
      - tests/test_blocks.py::test_graph_and_related_markers_keep_their_spellings
      - tests/test_blocks.py::test_attribute_problems_make_a_block_unreadable
      - tests/test_blocks.py::test_a_block_needs_its_own_closing_marker
      - tests/test_blocks.py::test_check_reports_unreadable_unselectable_and_stale_blocks
      - tests/test_blocks.py::test_replace_rewrites_only_the_lines_between_the_markers
      - tests/test_mermaid.py::test_matching_block_is_clean_and_stale_block_warns_with_line
      - tests/test_mermaid.py::test_invalid_markers_warn_and_fenced_examples_are_skipped
      - tests/test_related.py::test_a_stale_view_names_the_view_and_declaration_and_passes_after_regeneration
      - tests/test_related.py::test_an_unreadable_view_is_reported
  dependency-loader:
    requires: []
    checks:
      - tests/test_dependencies.py::test_dirty_pinned_input_fails_check_and_query
  diagnostic-shape:
    requires: []
    checks:
      - tests/test_ubiq.py::test_a_diagnostic_severity_is_the_policy_severity_type
      - tests/test_review.py::test_compare_and_check_report_a_diagnostic_in_one_json_form
      - tests/test_query.py::test_query_reports_the_schema_diagnostics_that_check_reports
  edge-field-kinds:
    requires: []
    checks:
      - tests/test_graph.py::test_edge_fields_map_each_field_to_its_kind
      - tests/test_graph.py::test_an_edge_field_declares_one_kind
      - tests/test_tracking.py::test_annotation_cannot_reuse_a_built_in_edge_kind
  build-namespace:
    requires: []
    checks:
      - tests/test_external_traversal.py::test_dependency_without_records_keeps_its_namespace
      - tests/test_external_review.py::test_transitive_pin_upgrade_reaches_local_caller
  file-helpers:
    issue: 434
    requires: []
    branch: claude/kind-tesla-ttd6zl
    base: main
    pr: 447
    checks:
      - tests/test_files.py::test_file_helpers_are_defined_in_files_and_not_in_build
      - tests/test_files.py::test_expand_and_close_docs_record_their_reasons_in_a_trace
  glossary-module:
    issue: 435
    requires: [file-helpers]
    branch: claude/kind-tesla-ttd6zl
    base: main
    pr: 447
    checks:
      - tests/test_glossary.py::test_load_glossary_takes_only_the_configuration_and_the_namespace
      - tests/test_glossary.py::test_the_glossary_module_does_not_import_build
      - tests/test_glossary.py::test_each_loaded_record_takes_the_namespace
  dependency-load:
    issue: 436
    requires: [glossary-module]
    branch: claude/kind-tesla-ttd6zl
    base: main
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
      - tests/test_schema_cache.py::test_the_cache_keeps_at_most_its_bound_of_parsed_files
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
  record-index:
    issue: 437
    requires: []
  module-map:
    issue: 438
    requires: []
    branch: claude/kind-tesla-ttd6zl
    base: main
    pr: 447
    checks:
      - tests/test_module_map.py::test_the_committed_module_map_matches_the_imports
      - tests/test_module_map.py::test_a_new_import_makes_the_map_stale_until_it_is_regenerated
      - tests/test_module_map.py::test_imports_are_drawn_by_when_they_run
  bot-markers:
    issue: 439
    requires: []
    branch: claude/kind-tesla-ttd6zl
    base: main
    pr: 447
    checks:
      - tests/test_sync.py::test_github_has_no_unused_bot_markers_reader
      - tests/test_sync.py::test_proof_comments_are_paginated_and_only_bot_comments_count
  unreferenced-symbols:
    issue: 440
    requires: []
  schema-table:
    issue: 441
    requires: []
    branch: claude/kind-tesla-ttd6zl
    base: main
    pr: 447
    checks:
      - tests/test_schema_diagram.py::test_table_lists_each_field_with_its_constraints_and_links
      - tests/test_schema_diagram.py::test_invalid_schema_never_prints_a_partial_table
---

# Simplify ubiq's internals

An architecture review found the same responsibilities implemented in several modules. Each step gives one responsibility one owner, and the first step fixes a crash found during the review. A step gets `checks:`, `status`, and `review` in the pull request that starts its work, which cites the tests that prove it, so no step is proved, and closed, before the work lands. See [plan behavior](../github-sync.md#plan-behavior) for how each step syncs.

`schema-file-walk` starts after `load-data-errors`, and `record-kind-readers` starts after `schema-file-walk`. Their step issues are open, so the pull requests for those two steps set `requires` to name the step before each. `glossary-module` starts after `file-helpers`, and `dependency-load` starts after `glossary-module`; their issues are open, so their `requires` name the step before each. `display-path`, `annotation-errors`, `schema-cache`, and `remaining-readers` are tracked by their pull requests and have no issue. `record-index` and `unreferenced-symbols` have issues and no blocker yet, so their `requires` stay empty.

- `load-data-errors`: [schemas.py](../../src/ubiq/schemas.py) `load_data` can raise five kinds of error, and its callers catch twelve different sets of them. The tuple `cycles.READ_ERRORS` and the tuple `decisions.LOAD_ERRORS` are the same, and each is defined separately. The review found a crash: with `sync` and `adoption` configured, a schema-bound frontmatter file with invalid YAML or a non-string key stops `ubiq check` with a traceback instead of reporting E009, because `tracked_records` in [sync.py](../../src/ubiq/sync.py) catches only `ValueError` and `OSError`, and the adoption rule in [build.py](../../src/ubiq/build.py) does not catch the rest. Make `load_data` raise one error type, and have each caller catch that type. A regression test shows E009 and no crash for this case.
- `schema-file-walk`: The loop that walks a schema binding's files and parses their frontmatter lives in `assess_schemas` in [schemas.py](../../src/ubiq/schemas.py), and seven copies repeat it: two in [step_refs.py](../../src/ubiq/step_refs.py), one in [cycles.py](../../src/ubiq/cycles.py), `xref_refs` and `single_diagnostics` in schemas.py, and `tracked_records` and `_part_of_records` in sync.py. One `ubiq check` of this repository parses each goal and plan file about 16 times with two YAML loaders. Add one helper that yields each schema-bound file with its data, frontmatter text, and annotations, and make the seven copies use it.
- `record-kind-readers`: Goal, plan, feature, and decision records are read by separate functions, and each set has its own error handling. The readers are `load_goal`, `load_plan`, and `_load_feature` in sync.py, `load_decisions` in [decisions.py](../../src/ubiq/decisions.py), `load_features` in [plan.py](../../src/ubiq/plan.py), and two loops in `build` in build.py. Make these readers take the files that `schema-file-walk` loads, so every kind reads its files the same way. A single config section that declares each record kind once is out of scope; reconsider it after this step.
- `marked-blocks`: [mermaid.py](../../src/ubiq/mermaid.py) and [related.py](../../src/ubiq/related.py) each parse `<!-- ubiq:... -->` markers with nearly identical code for fence tracking, attribute parsing, the open and close search, and the stale-block check. Other generated blocks in [adoption.py](../../src/ubiq/adoption.py), [decisions.py](../../src/ubiq/decisions.py), [support_check.py](../../src/ubiq/support_check.py), and the README sections in [scan.py](../../src/ubiq/scan.py) and [readmes.py](../../src/ubiq/readmes.py) each find and replace their own markers, in three marker styles. Add one module, `src/ubiq/blocks.py`, that parses and replaces marked blocks. It starts with the graph and related views, and the same pull request moves every other marker style onto it: the support table, the `:start` and `:end` markers for adoption and the README sections, and `ubiq-decisions`. Keep every existing marker spelling working.
- `dependency-loader`: `assemble_layout` in build.py and `_query_repositories` in [cli.py](../../src/ubiq/cli.py) each load the repositories in `edges.external`, and each passes a different file list to `validate_checkout`. `ubiq check` leaves out historical docs and schema-declared inputs, while `ubiq query` leaves out README membership files. First add a test that shows whether a dirty pinned file fails both commands. Then add one function that loads a dependency and lists its pinned inputs for both commands.
- `diagnostic-shape`: `Diagnostic.severity` in [check.py](../../src/ubiq/check.py) is a string, but the reference policies use the `Severity` enum in [kinds.py](../../src/ubiq/kinds.py), and `at()` converts between the two. `_diagnostics_json` in cli.py and `finding` in [coverage.py](../../src/ubiq/coverage.py) each turn diagnostics into JSON, in two different ways. [query.py](../../src/ubiq/query.py) builds E005, E008, E009, and E010 as dictionaries from the same bindings that `check_schemas` turns into diagnostics. Use one severity type and one JSON form, and have query.py reuse the schema diagnostics.
- `edge-field-kinds`: `EdgeConfig` in [config.py](../../src/ubiq/config.py) has three parallel tuples, `invoke_fields`, `route_fields`, and `reference_fields`. `_kind` in [graph.py](../../src/ubiq/graph.py) checks each one, and config.py checks every pair of them for overlap. The built-in edge kinds are listed twice, as `KINDS` in graph.py and as `RESERVED` in [xref.py](../../src/ubiq/xref.py). Replace the three tuples with one mapping from field to edge kind, and keep one list of built-in kinds.
- `build-namespace`: `build` in build.py receives a dependency's namespace but does not keep it. `Build.composition_path` and `_side` in cli.py recover it from the first record's `repository`, which is None for a dependency with no records. `Term.repository` is set in two places, in `build` and in `Repository.__post_init__` in graph.py. Make `Build` keep its namespace, set `Term.repository` in one place, and build the review side from the `Build`.
- `file-helpers`: Move `ScanTrace`, `_ignored`, `expand`, `close_docs`, and `installed` out of build.py into `src/ubiq/files.py`. The `display-path` step creates that module with `display_path` in it, and this step moves the rest of the helpers into the same module. The glossary has to leave build.py without an import cycle, and these helpers are what it shares with build.py. This step lands before `glossary-module`.
- `glossary-module`: Move `load_glossary` from build.py into a new `src/ubiq/glossary.py`, with `Config` and the namespace as its only inputs. Its callers are `build` and `assemble_layout` in build.py, and `cmd_query` and `_query_repositories` in cli.py. It lands after `file-helpers` and before `dependency-load`, so the dependency loader calls the glossary module and not build.py. `Config` stays one object loaded once, not per-section slices: the sections cross-validate, and the YAML parse is cheap.
- `dependency-load`: The step `dependency-loader` unified the list of pinned inputs, but `assemble_layout` in build.py (`ubiq check`) and `_query_repositories` in cli.py (`ubiq query`) still each load a dependency's config and glossary themselves. Their only real difference is policy: when a legacy unnamed dependency's glossary is invalid, `check` reports it as unread and continues, and `query` marks it unavailable. Add one loader that returns either a loaded dependency (config, glossary, and pinned inputs) or an unavailable result with a reason, and let each command decide how to report it. Move `declared_inputs` from [query.py](../../src/ubiq/query.py) into [schemas.py](../../src/ubiq/schemas.py) in the same step, because build.py should not import query.py.
- `display-path`: Five functions show a path relative to the root when it is inside the root: `display_path` in build.py, `_path` in query.py, `_display` in [coverage.py](../../src/ubiq/coverage.py), `_display` in [symbols.py](../../src/ubiq/symbols.py), and `Diagnostic.as_json` in [check.py](../../src/ubiq/check.py). Add one helper, `display_path` in a new `src/ubiq/files.py`, and make the five use it.
- `annotation-errors`: `_annotations` in schemas.py raises an uncaught `AttributeError`, and `ubiq check` stops with a traceback, when a schema's `properties` value is not a mapping. Report that case as a schema error instead, and add a regression test.
- `schema-cache`: `ubiq check` loads a schema file again for every binding that uses it, so one check of this repository loads `primitives.json` about 181 times. Load each schema once per check and share the result. The same step checks each schema against the metaschema once per check. Today `_annotations` in schemas.py calls `Draft202012Validator.check_schema` again on a schema that `bound_schema` already checked, about 150 times in one check of this repository.
- `remaining-readers`: [support_check.py](../../src/ubiq/support_check.py) and symbols.py still read their records with `load_data`. After `record-kind-readers`, make them read through `record_files` and `read_frontmatter`, so every record reader shares one path and one error type.
- `record-index`: One `ubiq check` should parse each file once. Build one index of the corpus in `build`, and pass it to every rule. The index replaces the text-keyed `_read` cache that `schema-file-walk` adds. A cache keyed on text still reads each file and hashes its text on every call, so the single parse depends on each rule going through it. An index built once in `build` and passed to the rules makes the single parse structural, and it gives every rule one shared view of the corpus from a single tree walk. `remaining-readers` has landed. The [record index design](#record-index-design) below is a draft for review, and no one implements it until it is approved.
- `module-map`: A Mermaid flowchart shows the import hierarchy of the modules in `src/ubiq`: the core load path `config` to `glossary` to `records` and `schemas` to `build` to `rules`. A small `ast` script generates it from the Python imports, and CI compares the output to the committed diagram, so the diagram cannot drift from the code, as [record_maps.py](../../src/ubiq/record_maps.py) keeps record maps in step with their records. Later it could become a `view=imports` on the `ubiq:graph` marker.
- `bot-markers`: Remove the dead `GitHub.bot_markers` in sync.py and its entry in `vulture_whitelist.py`. The whitelist comes from PR #410, which adds vulture to CI. Do this after the open pull requests that edit sync.py land.
- `unreferenced-symbols`: A ubiq check reports every public symbol of a module under `symbols.coverage` that has no reference in code, tests, or a record, unless its record says why not, for example `form: entry-point`. It builds on the use graph `_uses` in symbols.py. It first widens `symbols.coverage`, which covers only sync.py, plan.py, and readmes.py today. It starts as a warning, and over time it replaces the vulture whitelist. Its shape may follow a pending design decision on per-tool overlays and schemas, where rules own their schema, so this step states the outcome and leaves the mechanism open.
- `schema-table`: `ubiq schema-diagram` ([cli.py](../../src/ubiq/cli.py), [schema class diagrams](../spec.md#schema-class-diagrams)) prints a Mermaid class diagram with field names and `x-ubiq-ref` links only. Add a table form, `--format table` or a sibling `schema-table` command, that prints one table per bound schema in `.ubiq/schemas/`. Each table has these columns: field, type, required, expected values (enum, const, or pattern), description, and links to (`x-ubiq-ref`). A later "used by" column, with record counts and the rules that read the field, waits for `record-index`. The table could also be a generated view behind a `<!-- ubiq:schema-table -->` marker in the docs.

## Record index design

This is a draft design for the `record-index` step (#437), for review before any code. It names what the index holds, who builds it, the alternatives, and an order of sub-steps that each keep the tests green. Nothing here is in `checks:` yet; each sub-step cites its tests in the pull request that starts it.

### The problem

Measured on `main` at 981fb11, one `ubiq check` of this repository, with throwaway instrumentation:

| What | Count |
| --- | --- |
| `Path.read_text` calls | 4,027 on 351 distinct files; 134 files are read once |
| Most-read files | `primitives.json` 195 times; each goal file 39 to 61 times |
| YAML parses | 996 of 176 distinct texts (293 distinct text and loader pairs) |
| Frontmatter parses through `parse_frontmatter` | 658: `discover` 216, `restated_values` 200, `shared_fields` 115, `parse_record` 100 |
| `Glob.walk` tree walks | 177, of which 113 come from `_selected` in `assess_schemas` and `schema_files` |
| Metaschema checks (`check_schema`) | 361, for 18 schema files |
| `ast.parse` of test and source files | 422, mostly `proof.defined` |

The check takes about 5.5 seconds. Reading is cheap (0.08 seconds of profile time); parsing is not. YAML takes 1.3 seconds, and 82% of those parses repeat a text already parsed. Metaschema checks take 0.9 seconds and `ast.parse` 0.9 seconds.

Four caches hide part of the repetition, and each keys on something different: `_parse_once` in [schemas.py](../../src/ubiq/schemas.py) on text, `_read_fields` in [records.py](../../src/ubiq/records.py) on modification time and size, `interpret` in [markdown.py](../../src/ubiq/markdown.py) on text, and `_schema_data` on a SHA-256 of the text. Each lives for the process, so each needs its own rule for when a file has changed. A reader that skips its module's cache, such as `restated_values` in [check.py](../../src/ubiq/check.py), `discover` in [discovery.py](../../src/ubiq/discovery.py), or `Block.find` in [blocks.py](../../src/ubiq/blocks.py), reads and parses again. Frontmatter also has two parsers with different types: records read it with `_VocabularyLoader`, which keeps scalars as text, and schemas with `_TypedLoader`, which has JSON types. Both are correct for their callers, and the index keeps both.

### Recommendation

Add `src/ubiq/index.py` with an `Index` for one repository. `build` makes one index per repository in the composition and keeps it on `Build`; every rule already takes the `Build`. `ubiq query` and the dependency loader make the same index without `build`. The process-wide caches go away: an index lives for one command, so it never has to ask whether a file changed.

The index walks the tree once, eagerly, and reads contents lazily, once:

```python
class Entry:                     # one file of the corpus; each property is computed on first use
    path: Path                   # resolved
    text: str                    # raises LoadError, the same one every time
    frontmatter: dict            # _TypedLoader view (schemas)
    vocabulary: dict             # _VocabularyLoader view (records)
    document: Document           # markdown.interpret(text)

class Index:
    config: Config
    def files(self, globs) -> list[Path]          # matches from the one walk, minus `ignore`
    def entry(self, path) -> Entry                # the same Entry for the same path
    def schema(self, location) -> BoundSchema     # loaded, bundled, and metaschema-checked once
    reasons: ScanTrace                            # why each file is in the index, for explain
```

Each `Entry` property is a `cached_property`. The parsed values are shared, so callers must not change them, as today. Functions that take `cfg` only to find and read files, such as `check_schemas`, `check_cycles`, `within_diagnostics`, `decision_diagnostics`, `load_symbols`, and `check_support`, take the index instead, and read the configuration from `index.config`. mypy finds each call site that the change misses.

Selection stays where it is owned: the index answers "which files match these globs", and the configuration still says which globs a docs list, a glossary rule, a schema binding, or a record kind uses. Errors stay with the rule that owns them: the index stores a read or parse failure and raises it to each caller, so E005 and E009 keep their files and messages.

### Alternatives

| Option | What it is | For | Against |
| --- | --- | --- | --- |
| Keep the caches | Today's four caches, plus a cache for each reader that skips them | No migration | Each new reader must find the right cache. Files are still read 4,027 times, globs walked 177 times, and every cache needs a staleness key |
| Lazy memo per run | A `Reader` passed to each reader, which memoizes text and parses by path | Small change; parses once | Every caller still walks its own globs, and explain still traces each walk. It is a cache with a shorter life, not a view of the corpus |
| Full eager index | Walk, read, and parse every selected file up front in `build` | Simplest invariant | Parses files that no rule asks for, and moves read errors from the rule that owns them to `build` |
| Eager walk, lazy contents (recommended) | One walk up front; each file read and parsed on first use, then kept | One walk, one read, one parse per view. The selection doubles as the explain trace | Holds every read text for the command, a few megabytes here. A single walk must reproduce what each glob walk sees, including `followlinks` and pruning |

### Order of sub-steps

Each sub-step is one pull request that keeps the suite green and cites a test that fails on `main`. The counting tests patch `Path.read_text`, `yaml.load`, or `Glob.walk` on a fixture repository, so they fail on `main` and pass after the sub-step.

1. `index-frontmatter`: add the index with `Entry.text` and `Entry.frontmatter`. `schema_files`, `record_files`, `read_frontmatter`, and `assess_schemas` read through it, so every record reader does, since `record-kind-readers` and `remaining-readers` routed them there. Remove `_parse_once`. Check: `test_a_check_reads_each_schema_bound_file_once`.
2. `index-vocabulary`: add `Entry.vocabulary`. The glossary (`parse_record`, `shared_fields`), `discover`, `restated_values`, `readmes.declarations`, and `graph._meta` read through it. Remove `_read_fields` and `stamp`. Check: `test_a_check_parses_each_frontmatter_once_per_loader`.
3. `index-documents`: add `Entry.document`. `scan_file`, `Block.find`, `markdown.read` and `anchors`, and `record_maps` read through it. Remove the `interpret` and `_cached_anchors` caches. Check: `test_a_check_reads_each_file_once`.
4. `index-walk`: `Index.files` serves `expand`, `_selected`, `record_paths`, and `markdown_files` from one walk, and `ScanTrace` takes its reasons from it. The explain tests stay as they are and pin the output. Check: `test_a_check_walks_each_repository_once`.
5. `index-schemas`: `Index.schema` loads, bundles, and checks each schema location against the metaschema once. Remove `_schema_data`'s cache. Check: `test_a_check_checks_each_schema_location_against_the_metaschema_once`.
6. `index-query`: `ubiq query`, `load_dependency`, and its `loads` mapping keep an index per checkout, and `query.Corpus` holds it. Check: `test_query_of_all_repositories_reads_each_file_once`.

Steps 1 to 3 change readers only; 4 changes selection, which carries the most risk, so it comes after the reads are settled. 5 and 6 are independent of 4.

### Interactions

- `ubiq query` does not run `build`, so the index depends only on the configuration and the files, never on `build`. It sits below `glossary` and `schemas` in the [module map](../module-map.md).
- Dependencies get their own index, made once per checkout and shared through `loads`. Pinned inputs can become the files that a dependency's index selected, which keeps `check` and `query` from listing them separately again.
- Explain reads `Index.reasons` in place of the `ScanTrace` threaded through `expand`. Explain walks ignored directories that a check prunes, so the index walks them only when asked for reasons.
- Commands that write, such as `--write` and `ubiq sync`, make a new index after they write; the index never sees its own writes.
- The `schema-table` "used by" column can count each binding's records from `Index.files`. The rules that read a field cannot be found from the index without tracking each key lookup, which is fragile, so that half of the column waits for rules to declare the fields they read.

### Open questions

1. Should the index hold Python sources, so that `proof.defined` and `symbols` parse each test and module once? `ast.parse` costs 0.9 seconds a check, as much as the metaschema checks.
2. Should shared parsed values be made read-only, for example as `MappingProxyType`, or stay shared by convention as they are today?
3. The `schema-cache` step was to check each schema against the metaschema once per check, but a check makes 361 metaschema checks. Should sub-step 5 fix that, or should it be a fix to `schema-cache` first?
4. Should the six sub-steps be steps of this plan, each with its own issue, or sub-steps of `record-index` landed through one integration pull request?
5. Once approved, should this design move to a decision record under [decisions](../decisions/README.md)?
