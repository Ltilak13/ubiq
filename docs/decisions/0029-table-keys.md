---
name: table-keys
question: 64
status: accepted
closes: false
decided: 2026-12-15
by: Lucas accepted it in a Claude chat on 2026-12-15, after the review of pull request 710
options: [check no table keys, require a unique first column in every Markdown table, require a declared unique key in every table that ubiq generates or checks]
outcome:
  - Every table that ubiq generates or checks has a key, the column or columns that name what a row is about, and no two rows share it.
  - The key is the first column by default. A checked table names other key columns with `key=`, a comma-separated list of its headers, and a generated block's key is fixed by the code that writes it.
  - "`ubiq check` reports a repeated key at the later row with one diagnostic code of its own, W028, which a feature record owns. A key column that the table lacks is reported at the marker."
  - The check is generic. The marker machinery runs it on every generated or checked block that holds a table, so a new view gets it without its own test.
  - A table outside any marker is not checked. Grouped rows, edge lists and comparison matrices repeat their first column by design, and only a marker says which columns are the key.
---

# Give every generated or checked table a unique key

Pull request [710](https://github.com/Ltilak13/ubiq/pull/710) generated the spec's diagnostics
table from one registry, and the table had two rows for `W021`. Pull request
[715](https://github.com/Ltilak13/ubiq/pull/715) gave one of them its own code and pinned the
registry against a shared code, but that pin covers one table. Nothing kept the next generated
or checked table from repeating its key.

`question` is #64, the issue of plan [no-code-spec-views](../plans/no-code-spec-views.md),
as for [decision 0027](0027-markdown-structure-types.md). `closes` is false, because that issue
tracks the plan's other steps.

## Options

A unique first column in every Markdown table is the simplest rule, but it is wrong for about one
table in twenty in this repository. The support matrix in the [guide](../guide.md) has one row
per Python version, a plan's command table groups its rows, a goal's edge list repeats its source,
and decision 0021's matrix is keyed by two columns. Each would need a suppression or a worse
table.

Checking no keys leaves the defect that pull request 710 had to the next view.

A declared key on every table that ubiq generates or checks keeps the first column as the default
and lets the tables that need a composite key say so. The tables that ubiq owns already pass
through its markers, so one check covers them all. Step `table-keys` of plan
no-code-spec-views builds it.
