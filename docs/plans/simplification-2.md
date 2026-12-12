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
  schema-check-once:
    issue: 494
    requires: []
    branch: s2/schema-check-once
    base: main
    pr: 501
    checks:
      - tests/test_schema_cache.py::test_a_check_checks_each_schema_file_against_the_metaschema_once
  index-frontmatter:
    issue: 495
    requires: []
    branch: s2/index-frontmatter
    base: s2/schema-check-once
    pr: 507
    checks:
      - tests/test_index.py::test_a_check_reads_each_schema_bound_file_once
      - tests/test_index.py::test_a_rule_cannot_change_a_shared_parsed_value
  index-vocabulary:
    issue: 496
    requires: []
    branch: claude/sleepy-feynman-060cf5
    base: main
    pr: 508
    checks:
      - tests/test_index.py::test_a_check_parses_each_frontmatter_once_per_loader
  index-documents:
    issue: 497
    requires: []
    branch: s2/index-documents
    base: main
    pr: 512
    checks:
      - tests/test_index.py::test_a_check_reads_each_file_once
      - tests/test_index.py::test_a_check_parses_each_python_source_once
      - tests/test_index.py::test_a_rule_cannot_change_a_shared_document_or_syntax_tree
  index-walk:
    issue: 498
    requires: []
    branch: s2/index-walk
    base: s2/index-documents
    pr: 515
    checks:
      - tests/test_index.py::test_a_check_walks_each_repository_once
  index-schemas:
    issue: 499
    requires: []
    branch: s2/index-schemas
    base: main
    pr: 510
    checks:
      - tests/test_schema_cache.py::test_a_check_loads_each_schema_location_once
  index-query:
    issue: 500
    requires: []
    branch: claude/jolly-johnson-yl6ubl
    base: main
    pr: 511
    checks:
      - tests/test_query_repositories.py::test_query_of_all_repositories_reads_each_file_once
  unreferenced-symbols:
    issue: 440
    requires: [record-index]
    branch: s2/unreferenced-symbols
    base: s2/index-walk
    pr: 520
    checks:
      - tests/test_symbols.py::test_a_public_symbol_no_other_module_test_or_record_names_is_a_warning
      - tests/test_symbols.py::test_a_reference_or_an_entry_point_or_a_reason_clears_the_warning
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

- `record-index`: One index replaces the two frontmatter parsers and their caches: `_read` and `_parse_once` in [schemas.py](../../src/ubiq/schemas.py), whose process-wide cache is keyed on the text, and `_read_fields` and `parse_frontmatter` in [records.py](../../src/ubiq/records.py), whose cache is keyed on the path and modification time. Each repository gets one index for one command, and every rule reads the corpus through it. [Decision 0017](../decisions/0017-one-record-index-per-run.md) holds the design. `record-index` is the umbrella for the [record index steps](#record-index-steps) below.
- `unreferenced-symbols`: A new warning reports each public symbol of a module under `symbols.coverage` that has no reference in code, tests, or a record. It counts references from all three. Entry points are exempt without a record: the scripts in `[project.scripts]`, the commands in the CLI command table, and plugin hooks. Any other symbol is exempt when its symbol record sets the optional field `unreferenced` to the reason. `form: entry-point` is not an exemption, because [decision 0009](../decisions/0009-function-forms.md) makes `form` say how a function is implemented, not who calls it. The warning runs alongside vulture. Widening `symbols.coverage` is out of scope.
- `confirm-comments`: After `bot-markers`, `_fact_confirm` in sync.py still reads a `bot_markers` key from each issue, and only tests set it. The proof comments come from `GitHub.with_comments`, which adds `ubiq_comments`, and `_proof_markers` keeps only the comments by `BOT`. Remove the `bot_markers` read, and make the tests feed `ubiq_comments`, so they still show that a person's comment with the proof marker does not confirm a step and the bot's comment does.

## Record index steps

Lucas approved the record index design on 2026-12-07, and [decision 0017](../decisions/0017-one-record-index-per-run.md) records it: what the index holds, its guarantees, the alternatives, and how it interacts with `query`, dependencies, and explain. The steps below carry it out. They land later through one integration pull request, which follows [integration pull request](../agents/add-work.md#integration-pull-request): it names itself in each step's `pr`, keeps `issue` on every step that has one, `record-index` (#437) included, and cites each step's tests in `checks:`. `record-index` is proved when its seven steps are.

The order matters, but these steps have no issues yet, so their `requires` stay empty until the sync opens them, and the order is stated here. `schema-check-once` lands first. `index-frontmatter` follows it and adds the index. `index-vocabulary`, `index-documents`, and `index-walk` follow in that order. `index-schemas` and `index-query` need only `index-frontmatter`. `index-frontmatter`, `index-vocabulary`, and `index-documents` change readers only; `index-walk` changes selection, which carries the most risk, so it comes after the reads are settled.

Each step keeps the suite green and cites a test that fails on `main`. The counting tests patch `Path.read_text`, `yaml.load`, `ast.parse`, `Glob.walk`, or `check_schema` on a fixture repository, so they fail on `main` and pass after the step.

- `schema-check-once`: The `schema-cache` step was to check each schema against the metaschema once per check, but a check of this repository on 981fb11 makes 361 metaschema checks for 18 schema files. Find the paths that check a schema again, such as `_annotations` and `bound_schema` in [schemas.py](../../src/ubiq/schemas.py), and check each schema file once per check. Check: `test_a_check_checks_each_schema_file_against_the_metaschema_once`.
- `index-frontmatter`: Add `src/ubiq/index.py` with `Entry.text` and `Entry.frontmatter`. `schema_files`, `record_files`, `read_frontmatter`, and `assess_schemas` read through it, so every record reader does. Remove `_parse_once`. Each file is read and parsed at most once per index, and the parsed values are read-only. Checks: `test_a_check_reads_each_schema_bound_file_once` and `test_a_rule_cannot_change_a_shared_parsed_value`.
- `index-vocabulary`: Add `Entry.vocabulary`. The glossary (`parse_record`, `shared_fields`), `discover`, `restated_values`, `readmes.declarations`, and `graph._meta` read through it. Remove `_read_fields` and `stamp`. Check: `test_a_check_parses_each_frontmatter_once_per_loader`.
- `index-documents`: Add `Entry.document` and `Entry.syntax`. `scan_file`, `Block.find`, `markdown.read` and `anchors`, and `record_maps` read documents through it, and `proof.defined` and `symbols` read Python sources through it. Remove the `interpret` and `_cached_anchors` caches. A `Document` and an `ast` tree cannot be frozen, so a test fails when a check changes one. Checks: `test_a_check_reads_each_file_once`, `test_a_check_parses_each_python_source_once`, and `test_a_rule_cannot_change_a_shared_document_or_syntax_tree`.
- `index-walk`: `Index.walk` lists each directory once per index, and `expand`, `_selected`, `record_paths`, and `markdown_files` walk through it, so `ScanTrace` takes its reasons from that one walk. Each walker keeps its own pruning, depth, symlink, and error rules over the shared listings, which an `Index.files(globs)` that merged them would not. The explain tests stay as they are and pin the output. Check: `test_a_check_walks_each_repository_once`.
- `index-schemas`: `Index.schema` loads and bundles each schema location once, and keeps the single metaschema check from `schema-check-once`. Remove `_schema_data`'s cache. Check: `test_a_check_loads_each_schema_location_once`.
- `index-query`: `ubiq query`, `load_dependency`, and its `loads` mapping keep an index per checkout, and `query.Corpus` holds it. Check: `test_query_of_all_repositories_reads_each_file_once`.
