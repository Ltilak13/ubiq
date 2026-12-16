---
name: one-record-index-per-run
question: 437
status: accepted
closes: false
decided: 2026-12-07
by: Lucas, in the 2026-12-07 design reviews of the record index and of plan simplification-2
built: true
options: [keep the caches, one module-level cache shared by every reader, lazy memo per run, full eager index, eager walk with lazy contents]
outcome:
  - Each repository gets one index for one command, made by the run and passed explicitly. It walks the tree once, eagerly, and reads and parses each file on first use. No module-level or process-wide cache remains.
  - The index is the only way a command reads a file, and it covers every file a command reads, Python sources, Markdown documents, and schema files included, so `proof.defined` and `symbols` parse each test and module once.
  - Each file is read and parsed at most once per index. Every parsed value is memoized by resolved path.
  - Shared parsed values are read-only. The index returns frozen values, and where a value cannot be frozen, a test fails when a rule changes it.
  - The index never raises. It returns a read or parse error as a result, with the one error type that step `load-data-errors` introduced.
  - Rules get the index from the build they already receive. `check` and the sync accept an optional shared `index=`.
  - The `schema-cache` regression, 361 metaschema checks for 18 schema files on 981fb11, is fixed first as its own plan step, before any index step.
  - The migration is six plan steps of plan simplification-2, after the schema fix, and they land through one integration pull request.
---

# One record index per run

One ubiq command should do each piece of work once: one walk of the tree, one read of
each file, and one parse of each view of it. The `record-index` step of the
[simplification-2 plan](../plans/simplification-2.md#record-index-steps) carries this
out. This record holds the design. The plan holds its steps and their order.

## Why one index per run

- An index that a run creates and passes on makes the single parse structural.
  A test counts the parses through one shared index, and a reader that bypasses
  it has no cache to fall back on.
- A run's index cannot go stale between runs, because the next run makes a new
  one. No cache key has to detect an edit.
- A parse error is a value, so each rule reports it in its own way and no rule
  stops on another rule's error.

## The problem

Measured on `main` at 981fb11, one `ubiq check` of this repository, with throwaway
instrumentation:

| What | Count |
| --- | --- |
| `Path.read_text` calls | 4,027 on 351 distinct files; 134 files are read once |
| Most-read files | `primitives.json` 195 times; each goal file 39 to 61 times |
| YAML parses | 996 of 176 distinct texts (293 distinct text and loader pairs) |
| Frontmatter parses through `parse_frontmatter` | 658: `discover` 216, `restated_values` 200, `shared_fields` 115, `parse_record` 100 |
| `Glob.walk` tree walks | 177, of which 113 come from `_selected` in `assess_schemas` and `schema_files` |
| Metaschema checks (`check_schema`) | 361, for 18 schema files |
| `ast.parse` of test and source files | 422, mostly `proof.defined` |

The check takes about 5.5 seconds. Reading is cheap (0.08 seconds of profile time);
parsing is not. YAML takes 1.3 seconds, and 82% of those parses repeat a text already
parsed. Metaschema checks take 0.9 seconds and `ast.parse` 0.9 seconds.

Four caches hide part of the repetition, and each keys on something different:
`_parse_once` in [schemas.py](../../src/ubiq/schemas.py) on text, `_read_fields` in
[records.py](../../src/ubiq/records.py) on modification time and size, `interpret` in
[markdown.py](../../src/ubiq/markdown.py) on text, and `_schema_data` on a SHA-256 of
the text. Each lives for the process, so each needs its own rule for when a file has
changed. A reader that skips its module's cache, such as `restated_values` in
[check.py](../../src/ubiq/check.py), `discover` in
[discovery.py](../../src/ubiq/discovery.py), or `Block.find` in
[blocks.py](../../src/ubiq/blocks.py), reads and parses again. Frontmatter also has two
parsers with different types: records read it with `_VocabularyLoader`, which keeps
scalars as text, and schemas with `_TypedLoader`, which has JSON types. Both are correct
for their callers, and the index keeps both.

The `schema-cache` step was to check each schema against the metaschema once per check,
yet a check makes 361 metaschema checks for 18 schema files. That regression is fixed
on its own, before the index, so the index starts from a correct baseline.

## The index

Add `src/ubiq/index.py` with an `Index` for one repository. `build` makes one index per
repository in the composition and keeps it on `Build`; every rule already takes the
`Build`. `ubiq query` and the dependency loader make the same index without `build`. `check` and
the sync accept an optional shared `index=`, so a run that does both parses each file once.
The process-wide caches go away: an index lives for one command, so it never has to ask
whether a file changed.

The index walks the tree once, eagerly, and reads contents lazily:

```python
class Entry:                     # one file of the corpus; each property is computed on first use
    path: Path                   # resolved
    text: str                    # or the LoadError, the same one every time
    frontmatter: Mapping         # _TypedLoader view (schemas), frozen
    vocabulary: Mapping          # _VocabularyLoader view (records), frozen
    document: Document           # markdown.interpret(text)
    syntax: ast.Module           # ast.parse(text), for Python sources

class Index:
    config: Config
    def files(self, globs) -> list[Path]          # matches from the one walk, minus `ignore`
    def entry(self, path) -> Entry                # the same Entry for the same path
    def schema(self, location) -> BoundSchema     # loaded, bundled, and metaschema-checked once
    reasons: ScanTrace                            # why each file is in the index, for explain
```

Two guarantees hold for every `Entry`:

- **Memoized.** Each file is read at most once per index, and each view of it is parsed
  at most once per index. Each property is a `cached_property`, and `entry` returns the
  same `Entry` for the same resolved path. A read or parse failure is kept too, and each
  caller gets an equal failure back: a new `LoadError` with the same message.
- **Read-only.** The parsed values are shared by every rule, so no rule may change them.
  The index returns frozen values: mappings as `FrozenDict` and lists as `FrozenList`,
  subclasses of `dict` and `list` whose changing methods raise `TypeError`. They stay
  `dict` and `list` because jsonschema checks `object` and `array` against those types
  and `json.dumps` refuses a `MappingProxyType`; `MappingProxyType` and tuples, as first
  decided, would have needed a custom type checker on every validator and a copy before
  every dump. An unbound base method, such as `dict.__setitem__(value, key, item)`, still
  changes a frozen value; no rule does that, and the read-only test catches the usual
  ways. Where freezing a type is not practical, such as an `ast` tree or a `Document`, a
  test fails when a rule changes a shared value. Lucas agreed to the `FrozenDict` form on
  2026-12-12, in step `index-frontmatter`.

Python sources are entries like any other file. `proof.defined` and `symbols` read
`Entry.syntax`, so a check parses each test and module once, which removes most of the
0.9 seconds of `ast.parse`.

Functions that take `cfg` only to find and read files, such as `check_schemas`,
`check_cycles`, `within_diagnostics`, `decision_diagnostics`, `load_symbols`, and
`check_support`, take the index instead, and read the configuration from `index.config`.
mypy finds each call site that the change misses.

Selection stays where it is owned: the index answers "which files match these globs",
and the configuration still says which globs a docs list, a glossary rule, a schema
binding, or a record kind uses. Errors stay with the rule that owns them: the index
never raises. It stores a read or parse failure once and returns it as a result, with the
one error type that step `load-data-errors` introduced, so each rule reports it in its own
way, no rule stops on another rule's error, and E005 and E009 keep their files and
messages.

## Alternatives

| Option | What it is | For | Against |
| --- | --- | --- | --- |
| Keep the caches | Today's four caches, plus a cache for each reader that skips them | No migration | Each new reader must find the right cache. Files are still read 4,027 times, globs walked 177 times, and every cache needs a staleness key |
| Lazy memo per run | A `Reader` passed to each reader, which memoizes text and parses by path | Small change; parses once | Every caller still walks its own globs, and explain still traces each walk. It is a cache with a shorter life, not a view of the corpus |
| Full eager index | Walk, read, and parse every selected file up front in `build` | Simplest invariant | Parses files that no rule asks for, and moves read errors from the rule that owns them to `build` |
| Eager walk, lazy contents (chosen) | One walk up front; each file read and parsed on first use, then kept | One walk, one read, one parse per view. The selection doubles as the explain trace | Holds every read text for the command, a few megabytes here. A single walk must reproduce what each glob walk sees, including `followlinks` and pruning |

## Interactions

- `ubiq query` does not run `build`, so the index depends only on the configuration and
  the files, never on `build`. It imports `records`, `schemas` and `markdown` to
  parse each view, so the modules it serves (`markdown`, `records`, `blocks` and
  `schemas`) import it inside the function that needs it. The types and loaders
  that all of them share sit in the leaf module `base`, which imports nothing
  from the index. See the [module map](../module-map.md).
- Dependencies get their own index, made once per checkout and shared through `loads`.
  Pinned inputs can become the files that a dependency's index selected, which keeps
  `check` and `query` from listing them separately again.
- Explain reads `Index.reasons` in place of the `ScanTrace` threaded through `expand`.
  Explain walks ignored directories that a check prunes, so the index walks them only
  when asked for reasons.
- Commands that write, such as `--write` and `ubiq sync`, make a new index after they
  write; the index never sees its own writes.
- The `schema-table` "used by" column can count each binding's records from
  `Index.files`. The rules that read a field cannot be found from the index without
  tracking each key lookup, which is fragile, so that half of the column waits for rules
  to declare the fields they read.
