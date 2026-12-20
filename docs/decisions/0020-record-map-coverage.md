---
name: record-map-coverage
question: 218
status: accepted
decided: 2026-12-08
by: Lucas accepted it in a Claude Code session on 2026-12-08
built: true
supersedes: record-map-placement
options: [keep the two pilot maps, map every view that ubiq maps selects, map every record with a relationship]
outcome:
  - Every view that `ubiq maps` selects has a managed block in its owner's file. No selected view stays prospective.
  - A single link, a flat list of siblings, or a field that repeats one value stays a link or a table. The selection rule in the spec's record maps section applies this, so `ubiq maps` never selects such a view. Code records AC9 is the worked case.
  - Each map sits beside its owner, inside a collapsed details block, with ordinary Markdown links generated from the same records. A large map stays in its owner's file, because `ubiq maps --write` writes only there and the collapsed block keeps it out of the reader's way.
  - Repository inventories and README placement cite this record. They do not restate it.
---

# Map every selected view

[Decision 0006](0006-record-map-placement.md) adopted two pilot maps: the
prerequisite map of the [no-code dogfood plan](../plans/no-code-dogfood.md) and
the AC6 evidence map of the [no-code specs goal](../goals/no-code-spec-goal.md).
The pilots worked. `ubiq maps` replaced the pilot script in
[#445](https://github.com/Ltilak13/ubiq/pull/445), and `ubiq check` reports a
stale map as W016.

The pilots left 20 views that `ubiq maps` selects without a map. Each of them
meets the threshold that 0006 set: a criterion with a supporting feature that
cites a check, or a plan with a step that branches or a chain of three steps.
A reader of those records had no map, while a reader of the pilot records did.
This decision adds a map for every selected view, so a qualifying record always
has one.

## What stays the same

The selection rule does not change. A view that `ubiq maps` reports empty stays
a link or a table, and AC9 of the [code records goal](../goals/code-records-goal.md)
is still the worked case. The [fact homes policy](../policies/fact-homes.md#diagrams)
still says when a table or list serves better than any map.

## What changes from 0006

- 0006 adopted two maps. This decision adopts every selected view.
- 0006 sent a larger or reused map to its own generated file. No map used that
  rule, and `ubiq maps --write` writes a block only in its owner's file. The
  largest map, the [frontmatter tracking plan](../plans/done/frontmatter-tracking.md)
  map, sits in that plan inside a collapsed block.
