---
term: fact homes policy
ns: policy
---

# Fact homes policy

Each fact has one home. This policy says where a fact lives, when it gets its
own file, how derived copies stay current, and when a diagram belongs in a doc.
This policy governs the [no-code spec goal](../goals/no-code-spec-goal.md)
and applies its rule.

## Where a fact lives

| Fact | Home | Checked by |
| --- | --- | --- |
| Values and contracts | Frontmatter | `ubiq check` (JSON Schema bindings), CUE for cross-field rules |
| Behavior | Gherkin scenarios in the record (`.feature.md`) | Cucumber, with generic steps |
| Rationale | Prose in the record or the document that owns it | Vale for writing rules, plus Ubiq's own checks |
| Relationships between records | Reference fields such as `uses`, read by `ubiq graph` | `ubiq check` |
| Diagrams of those relationships | Generated from the records, never hand-drawn | `ubiq check`, as [Diagrams](#diagrams) says |

Prose may link to a fact. It does not restate it. The
[no-code checks recipe](../no-code-checks.md) sets up each tool in pre-commit and CI.

## Record or section

A fact gets its own Markdown file when it is a record. It is a record when any
of these is true:

- Other files link to it by name.
- It has fields that a schema checks.
- It has its own owner, status, or version.

Otherwise it is a section in the document that owns it. A section stays
linkable: Ubiq resolves links to GitHub heading slugs.

## Directory READMEs and AGENTS.md

A directory does not get a README or AGENTS.md because it has children.
A file that describes a directory's contents restates them and goes stale.

| Directory | README.md | AGENTS.md |
| --- | --- | --- |
| A collection of records, such as goals or decisions | Only when its records are otherwise unreachable, as their index | No |
| An example under `examples/` | Yes, to say what it shows and how to run it | No |
| Code or tooling, such as `src`, `tests`, or `scripts` | No | No |

Test fixtures are inputs to tests, so this table does not apply to them. A
fixture gets a README only when its provenance or refresh steps need a home.

The root AGENTS.md is the only agent entry file. The root CLAUDE.md only
imports it. When a path needs its own agent rule, add a row to the routing
table or a rule scoped to that path. Add a nested AGENTS.md only when neither
can express the rule.

A collection's records are unreachable when no relative-link path leads to
them from the root README. The
[human-agent readability goal](../goals/human-agent-readability-goal.md)
states that requirement in AC9. Generate the index from the records when you
can, as a derived file.

## Derived files

A derived file is any file a command writes from its sources, such as a
generated glossary view or a generated section between markers.

- Do not regenerate on save. Mid-edit output is noisy and unreviewed.
- Pre-commit runs each generator and fails when a derived file is stale.
- CI runs the same generators in check mode, so a stale file fails the pull request.
- Each generator writes every output it owns and gives the same output for the same input.
  This keeps all affected files current without a list of affected files.
- Mark each derived file or section as generated, and name the command that writes it.

## Diagrams

Use a diagram only for relationships or sequences that a table or list shows less clearly.

- When the nodes and arrows are records and their edges, generate the diagram
  with a `<!-- ubiq:graph -->` block. `ubiq check` reports W009 when the block
  differs from `ubiq graph`.
- A hand-drawn Mermaid diagram is acceptable only for an idea with no record
  counterpart. A diagram that opts in to checking is held to its records, and
  W015 reports a node that resolves to no record or an arrow that the records
  do not support. See [Checking authored
  diagrams](../spec.md#checking-authored-diagrams).
- Give each Mermaid diagram `accTitle` and `accDescr`, so readers without the
  rendered image get the same account.

## What is checked today

`ubiq check` validates this record's frontmatter and its links. It checks
these parts of the rules above:

- Schema bindings check frontmatter values.
- W009, W013 and W016 report a generated graph, related or map block that
  differs from its command's output. W015 reports a checked diagram that
  disagrees with its records.
- W023 reports a row of a [checked table](../spec.md#checked-tables) that the
  records do not support, W025 an item of a [checked list](../spec.md#checked-lists), and W026 a box of a
  [checked task list](../spec.md#checked-task-lists), and W027 a document that lacks a section that
  a [checked outline](../spec.md#checked-outlines) requires.
- W007 reports a relative link to a missing file.
- W008 reports prose that repeats the value of a field the record declares in
  `restated_values`.

It does not check that a directory follows the README and AGENTS.md table, or
that a fact has one home. Pre-commit and CI run the generators in check mode, so
a stale derived file fails the pull request. The no-code spec goal tracks the
remaining checks in AC1, AC8, and AC9.

## Pending change

Decision 0008 ([english source](../decisions/0008-english-source.md)) makes the
English the only edited source of a module record, and the frontmatter a derived
section. A pre-commit hook writes it instead of failing on a stale copy, and the
schema binding still checks it. The [markdown compiler prototype](../research/prototypes/markdown-compiler/README.md#edit-the-english)
builds this for its one record. Ubiq itself does not write a module's frontmatter
yet ([plan english-source](../plans/english-source.md)), so other module records
keep frontmatter that people edit. Records that are not modules keep this policy
as written.
