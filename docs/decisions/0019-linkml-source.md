---
name: linkml-source
question: 89
status: accepted
decided: 2026-12-12
by: Lucas accepted it in a Claude Code session on 2026-12-12
built: true
options: [LinkML as the source of ubiq's own schemas, YAML JSON Schema as the only source]
outcome:
  - LinkML is not the source of ubiq's own schemas. The schemas in `.ubiq/schemas/` stay hand-written JSON Schema 2020-12 in YAML, as decision 0018 set.
  - A repository that uses ubiq may still generate its schemas from LinkML under decision 0018, when the committed JSON Schema keeps every required constraint. On LinkML 1.12.1 it does not without post-processing.
  - The trial source and comparison script stay in `docs/research/prototypes/linkml-trial` so the trial can run again on a later LinkML release.
closes: false
---

# Keep LinkML out of ubiq's own schemas

[Decision 0018](0018-schema-contract.md) left one question open: whether LinkML
becomes the source of ubiq's own schemas. The `linkml-trial` step of the
[schema authoring plan](../plans/schema-authoring.md) wrote the plan schema in
LinkML and compared the generated JSON Schema with `plan.yaml`. The
[trial results](../research/schema-languages.md#linkml-trial-results) hold the
evidence.

The generated schema agrees with `plan.yaml` on 11 of 24 cases. It rejects 6 of
the 10 plan records in this repository, accepts 5 values that `plan.yaml`
rejects, drops every `x-ubiq-ref` edge, and is written in Draft 2019-09, which
ubiq refuses with E008. The schema change workflow rejects a lossy export, and
fixing each loss after generation would make the fix-up script the real source.

## What would reopen this

A LinkML release whose generator writes Draft 2020-12, keeps structured
annotations, and expresses a single-or-list slot and a boolean constant. Run the
commands in [docs/research/prototypes/linkml-trial](../research/prototypes/linkml-trial/README.md)
again; the comparison must agree on every case.

`closes` is `false` because question #89 is the domain model goal's AC2
criterion issue, which this decision does not settle.
