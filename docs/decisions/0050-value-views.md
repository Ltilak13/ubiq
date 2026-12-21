---
name: value-views
question: 63
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-20
by: "An agent proposed it for step value-views-decision of plan value-views, at the owner's request of 2026-12-20"
options: [frontmatter declares each value and every other copy is a checked view, prose declares the value and frontmatter is derived, code declares the value and the record is extracted from it, a separate record kind for constants]
outcome:
  - "A value has one home, a frontmatter field of a record. Every other place that shows it is a view that `ubiq check` compares with the field: the label of a field link in prose, and the literal assigned to a Python constant. A Python constant and a frontmatter value such as `pct: 10` are the same thing to a reader. This follows decision 0003 (the record declares, Python is a checked view) and decision 0021 (a field link is a view of its field)."
  - "A field link's fragment may be a dotted path into nested maps, such as `[3](sync.md#symbols.MAX_READ_WORKERS.value)`. A top-level field whose name is the whole fragment wins, then a heading or HTML anchor wins as today, then the path is walked. A map key may itself contain a dot (symbol keys such as `GitHub.snapshot` do), so at each level the longest key that is a prefix of the rest of the fragment is taken. A path does not index a list. A path that names no value is E013, as a missing field is today."
  - "A symbol entry for a module-level constant may declare `value`. `ubiq check` compares it with the literal assigned in the module and reports a mismatch that names both places (E010, like a signature mismatch). A constant whose assignment is not a literal cannot declare `value`. The check does not write Python: `ubiq sync` rewriting the literal is left out of this decision."
  - "`ubiq sync` rewrites a restatement that W008 reports (a bare value in a record's prose that repeats one of the configured `restated_values` fields) into a field link such as `[10](#pct)`. It prints the diff unless `--write` is given, as `ubiq sync` already does. It skips a value that two configured fields of the record share, and reports it."
  - "A field link can declare its field. When a field link names a top-level field that the frontmatter lacks, and a schema bound to the record defines that field, `ubiq sync` writes the field from the label, typed through the schema. Two links to one missing field with different labels are reported and nothing is written. A fragment that no bound schema defines stays E013, so a mistyped fragment still fails. This is the remaining part of issue #63 and of AC3 of the no-code spec goal."
  - "Direction rules do not change. Decision 0021's three-way rule (label, field, baseline at HEAD) still decides which side wins for an existing field. This replaces the simpler \"frontmatter wins a disagreement\" scenario in the text of issue #63."
  - "Nested fields are checked, and `ubiq sync` rewrites their labels when the field changed, but an edited label of a nested field is reported and not carried back (the in-place rewrite handles a top-level field only)."
---

# One home for a value, and checked views of it

The owner wants to read values in prose, constants especially. Today a constant in code
cannot be shown in prose: a symbol entry is nested, and a field link reaches only a
top-level field. A bare restatement of a value in prose only warns (W008), and a field
link to a field that the frontmatter lacks fails (E013) with no way to declare the field.
This record gives each value one home and makes every other copy a view that a check reads.

`question` is #63. `closes` is `false` because the issue stays open until step
`declared-fields` of plan [value-views](../plans/value-views.md) builds the part that
remains.

## Options

- **Frontmatter declares each value and every other copy is a checked view.** This is the
  outcome. It extends two accepted decisions: the record declares and Python is a checked
  view ([decision 0003](0003-symbol-records.md)), and a field link is a view of its field
  ([decision 0021](0021-view-baseline.md)).
- **Prose declares the value and frontmatter is derived.** A reader sees the value where
  they read, but a value in a sentence has no type, no schema and no name. Every other
  check reads the field, so the field would have to be parsed back out of the sentence.
- **Code declares the value and the record is extracted from it.** The code is the
  only home, but the record then depends on a language and on parsing it, and a value that
  is not a literal has no extraction. Decision 0003 chose the other direction.
- **A separate record kind for constants.** It gives a constant a schema, and it adds a
  second place that names the symbol the symbol entry already names.

## What changes

A symbol entry gets a `value` that the check compares with the module's literal, and a
field link can reach it through a dotted path. Prose then shows `3` as a link that fails
when the constant changes in either place. The same path reaches any nested value of a
record, so the change is not limited to constants.

Two smaller changes close the gaps in the no-code spec goal. The sync rewrites a
restatement into a link, so a warning has a fix that a command applies. The sync also
writes a field that a link declares, so a person can write the value in the sentence first
and let the schema give it a type.

## What stays the same

- The [spec](../spec.md#editing-a-field-link) still says how a label and a field are
  compared and written, and who wins. This record adds the case of a field that does not
  exist yet.
- A mistyped fragment still fails. A schema must define the field before a link can
  declare it.
- Python is never written by the check, and [decision 0003](0003-symbol-records.md) is
  not changed: `ubiq check` compares and reports.

## Open points

- Whether `ubiq sync` rewrites the Python literal when the field changed. It needs a
  language-aware edit that keeps the surrounding code.
- Whether an edited label of a nested field is carried back to the field. The in-place
  rewrite handles a top-level field line only.
- Whether the dotted path reaches list items, such as `items.0.name`.
- Whether a constant that is not a literal needs a view, such as a computed default.
