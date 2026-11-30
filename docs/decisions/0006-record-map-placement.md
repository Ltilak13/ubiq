---
name: record-map-placement
question: 218
closes: false
status: accepted
decided: 2026-11-30
by: Ltilak13
options: [map every record with a relationship, map only where the chain is worth inspecting, keep every view as a table]
outcome:
  - Two pilot maps are adopted. The plan prerequisite map is in the no-code dogfood plan, and the goal evidence map for AC6 is in the no-code specs goal.
  - A single link, a flat list of siblings, or a field that repeats one value stays a link or a table. Code records AC9 is the worked case.
  - A small map sits beside its owning record, inside a collapsed details block, with ordinary Markdown links generated from the same records. A larger or reused map goes to one generated file that the owner links to.
  - Repository inventories and README placement cite this record. They do not restate it.
---

# Which records get a map

The rule comes from the view-selection table in
[#218](https://github.com/Ltilak13/ubiq/issues/218). Choose the view by the
reader's question and the typed relationships the record has. A connected node
alone does not qualify. This record holds the result of applying that rule, so
the other documents link here.

## Maps adopted

| Map | Owner | Why it qualifies |
| --- | --- | --- |
| Plan prerequisites | [no-code dogfood plan](../plans/no-code-dogfood.md) | Many steps with prerequisites, so the order is easier to see than to read |
| Criterion evidence for AC6 | [no-code specs goal](../goals/no-code-spec-goal.md#acceptance-evidence) | A chain of criterion, tracking issue, feature and check that a reviewer follows to the proof |

## Kept as a link or a table

[AC9 of the code records goal](../goals/code-records-goal.md) was considered
for a map. The record holds no supporting feature or check, only a gap and one
tracking issue, [#156](https://github.com/Ltilak13/ubiq/issues/156). The map
would draw the goal, AC9, and that one issue. The `issues` field already holds
that link, and the goal's prose links the
[feature interactions plan](../plans/feature-interactions.md). The goal and
criterion row of the selection table says a single link can stay a link, so AC9
stays a link. A map becomes worth adding when AC9 gains supporting features and
checks, as AC6 has.

Other views stay as tables because the reader compares values and does not
follow a chain. The case table in the
[inventory change section](../plans/no-code-dogfood.md#inventory-change-from-markdown)
is one. The criteria list in the no-code goal is another.

## Placement

- Keep a small map beside its owner, in a collapsed `details` block, with the
  generated link list under it. The map and the list come from the same record
  data, so they change together.
- Link a larger or reused map from its owner to one generated Markdown file.
  No map needs this yet.
- README placement follows the audience and membership rules in
  [#173](https://github.com/Ltilak13/ubiq/issues/173).
- Each map has `accTitle` and `accDescr`, and the
  [fact homes policy](../policies/fact-homes.md#diagrams) says when a table or
  list serves better than any map.
