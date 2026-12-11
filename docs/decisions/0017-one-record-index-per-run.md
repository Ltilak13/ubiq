---
name: one-record-index-per-run
question: 437
status: superseded
closes: false
decided: 2026-12-07
by: Lucas accepted it in the 2026-12-07 design review of plan simplification-2
options: [keep the two parser caches, one module-level cache shared by every reader, one index per command run passed explicitly]
outcome:
  - One record index replaces both frontmatter parsers and their caches, `schemas._read` with `_parse_once` and `records._read_fields` with `parse_frontmatter`. It is the only way a command reads a record file.
  - A command run creates one index and passes it explicitly. The index parses each file on the first request and keeps the result for that run only. No module-level cache remains.
  - The index never raises. It returns a parse error as a result, with the one error type that step `load-data-errors` introduced.
  - Rules get the index from the build they already receive. `check` and the sync accept an optional shared `index=`.
---

# One record index per run

Before this decision, two caches parsed record frontmatter. `_parse_once` in
[schemas.py](../../src/ubiq/schemas.py) is a process-wide cache keyed on a
file's text, so every reader still reads the file and hashes its text, and the
single parse holds only while each rule goes through it. `_read_fields` in
[records.py](../../src/ubiq/records.py) is keyed on the path and the
modification time, so a file edited within the clock's resolution can be read
stale. The two caches parse the same files with two YAML loaders and two error
types.

## Why one index per run

- An index that a run creates and passes on makes the single parse structural.
  A test counts the parses through one shared index, and a reader that bypasses
  it has no cache to fall back on.
- A run's index cannot go stale between runs, because the next run makes a new
  one. No cache key has to detect an edit.
- A parse error is a value, so each rule reports it in its own way and no rule
  stops on another rule's error.

## What stays

- The index keeps one result per file and per view. The schema view keeps JSON
  types, and the vocabulary view keeps scalars as written. The two views stay
  separate because they read the same text differently.
- Schema files are not records. Their cache from step `schema-cache` stays.

## Not decided here

- Whether the index also holds parsed Python sources or Markdown documents.
