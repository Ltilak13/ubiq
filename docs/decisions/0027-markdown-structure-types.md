---
name: markdown-structure-types
question: 64
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-14
by: proposed in a Claude Code session on 2026-12-14, for step structure-types-decision of plan no-code-spec-views
built: false
options: [keep deciding per feature which structure ubiq reads, name four core types only (Mermaid and table and schema and data), one inventory of every structure with five new checked structures]
outcome:
  - Ubiq keeps one inventory of the Markdown structures it treats as data. Each entry says what the structure holds and whether ubiq reads it. The inventory is the table in this record until a generated view replaces it.
  - "Nine structures are data today. A Mermaid diagram holds a graph of edges, a table holds rows of one shape, a schema holds a type, frontmatter and bound YAML or JSON hold an instance of a type, a link holds one edge, a field link holds one value, a fenced block holds an example, a Gherkin scenario holds a behaviour, and a comment marker holds a directive for a view."
  - "Five structures become data, each in its own plan step. An ordered list holds a sequence, a task list holds the state of each item, the outline of headings holds a tree of sections, a footnote holds a citation to evidence, and a callout holds a typed remark."
  - Images, emphasis and plain prose are not data. Ubiq reads prose for references and mentions only.
  - A structure is data in one of two ways. Ubiq generates it from the records and reports it when it is stale, or a person writes it and opts in to a check of it against the records.
  - An authored structure opts in with a marker. The marker is the word `ubiq:check` in the comment form of its host, as the Mermaid comment and the HTML comment are today. An unmarked structure keeps the behaviour it has today.
  - Ubiq never rewrites an authored structure. A check reports the line that the records do not support, and a person changes the line or the record.
  - The check of each authored structure has one diagnostic code of its own, and a feature record owns the marker and the code.
  - Footnotes and callouts are the weakest of the five. Each of their steps may end with a note that the structure stays unread, without a new decision.
---

# Name the Markdown structures that ubiq treats as data

Ubiq reads some Markdown structures as data and leaves the rest as text. Which ones, and
what kind of data each holds, is spread over the feature records. Hand-written tables became
checkable only in step `check-authored-tables` of plan
[no-code-spec-views](../plans/no-code-spec-views.md), and that step chose its marker, its
code and its limits again, as the authored-diagram step did before it. Lists, footnotes and
callouts are not read at all. This decision puts the structures in one inventory and fixes
the rule that the two authored checks already follow, so that the next structure does not
choose again. Step `structure-types-decision` of that plan tracks it, and the five steps
that add a structure wait for it.

`question` is #64, the issue of plan no-code-spec-views. The schema requires an issue, and
an agent does not write one by hand. `closes` is false, because that issue tracks the
plan's other steps.

## The inventory

| Structure | Holds | Today |
| --- | --- | --- |
| Mermaid diagram | A graph of edges | Generated, or authored and checked ([spec](../spec.md#checking-authored-diagrams)) |
| Table | Rows of one shape | Generated, or authored and checked ([spec](../spec.md#checked-tables)) |
| Schema | A type | Bound to files in `ubiq.yaml` ([spec](../spec.md#explicit-type-schemas)) |
| Frontmatter, bound YAML or JSON | An instance of a type | Checked against its schema |
| Link | One edge | Checked as a reference ([spec](../spec.md#reference-kinds)) |
| Field link | One value | Checked against the field ([spec](../spec.md#editing-a-field-link)) |
| Fenced block | An example | Field names and terms, in a language that opts in ([spec](../spec.md#configured-fenced-blocks)) |
| Gherkin scenario | A behaviour | Proof of the record it is tagged with ([sync](../github-sync.md#criterion-scenarios)) |
| Comment marker | A directive for a view | Read where a feature defines one |
| Ordered list | A sequence | Authored and checked ([spec](../spec.md#checked-lists)) |
| Task list | The state of each item | Authored and checked ([spec](../spec.md#checked-task-lists)) |
| Outline of headings | A tree of sections | Link targets and section boundaries, and the sections a marker requires ([spec](../spec.md#checked-outlines)) |
| Footnote | A citation to evidence | Not read: the link in it is checked as a link, and the [plan step](../plans/no-code-spec-views.md#structure-types) found no check worth a code |
| Callout (`> [!NOTE]`) | A typed remark | Not read: the links in it are checked as links, and the [plan step](../plans/no-code-spec-views.md#structure-types) found no check worth a code |
| Image, emphasis, plain prose | Not data | Out of scope |

Three rows say less than "checked" would. A fenced block is checked only for the field
names and terms of a language that `fences:` names; the
[checked examples goal](../goals/checked-examples-goal.md) owns the rest and is proposed.
A bulleted list is read in one place, between the README membership markers, as a list of
field links. A heading is an anchor for a link, and it starts a section for the
unlinked-mention check; no check reads the tree.

## The rule

Mermaid and tables already follow one rule, and the outcome states it for every structure.
A generated diagram or table sits between markers and is reported when it is stale. An
authored one opts in with `ubiq:check`, is checked as written, and is never rewritten. An
unmarked one is left alone. Each authored check has its own code and a feature record:
[graph-blocks](../../src/ubiq/features/graph-blocks.md) for diagrams and
[checked-tables](../../src/ubiq/features/checked-tables.md) for tables.

The rule covers authored structures only. A generated view may be rewritten by a command,
and [decision 0021](0021-view-baseline.md) says when an edit to one carries back to
frontmatter. Nothing here changes that.

## Options

- **Keep deciding per feature.** Nothing changes now. Each new structure chooses its
  marker, its code and its limits again, and no page says what ubiq reads.
- **Name four core types only: Mermaid, table, schema, data.** These hold the graph, the
  relation, the type and the instance, and they cover most facts. Lists and headings carry
  order and state in every plan and skill here, and they would stay unread.
- **One inventory, with five new structures.** This is the outcome. It names what exists,
  adds the structures that carry order, state, hierarchy, evidence and constraints, and
  gives them one rule.

## The five new structures

Each is one step of the plan, which says what its check would assert. They differ in
strength.

- An ordered list is the strongest. Procedures are written as numbered lists in the skills
  and references here, and plan records already hold an order (`requires`) that such a
  list restates.
- A task list is next. No Markdown file here uses one today, but the state that it would
  restate (`status`) is in the records, and GitHub renders it.
- The outline follows. [Decision 0015](0015-skill-procedures.md) already lists a skill's
  steps by their headings, so one use of the tree exists.
- A footnote and a callout are the weakest. No Markdown file here uses either today. A
  footnote's claim is the sentence that carries it and not the footnote, and a link to the
  evidence may already say all that a footnote would. A callout's remark is prose. Their
  steps may find that no check is worth its code.
