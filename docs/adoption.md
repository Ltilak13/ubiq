# Feature adoption

`ubiq adoption --write` generates the table below from this repository, and
`ubiq check` fails when it is stale. Do not edit it by hand.

<!-- ubiq:adoption:start -->
**40 shipped features:** 28 observed, 2 partial, 1 not applicable, 9 unknown.

| Feature | Status | Measured | Reason |
| --- | --- | --- | --- |
| [adoption-scorecard](../src/ubiq/features/adoption-scorecard.md#name) | observed | present | Observed in repository |
| [catalogs](../src/ubiq/features/catalogs.md#name) | observed | 4 catalog references | Observed in repository |
| [change-review](../src/ubiq/features/change-review.md#name) | observed | 1 CI compare steps | Observed in repository |
| [checked-lists](../src/ubiq/features/checked-lists.md#name) | observed | 1 files with checked lists | Observed in repository |
| [checked-outlines](../src/ubiq/features/checked-outlines.md#name) | observed | 1 files with checked outlines | Observed in repository |
| [checked-tables](../src/ubiq/features/checked-tables.md#name) | observed | 2 files with checked tables | Observed in repository |
| [checked-task-lists](../src/ubiq/features/checked-task-lists.md#name) | observed | 1 files with checked task lists | Observed in repository |
| [cited-tests](../src/ubiq/features/cited-tests.md#name) | observed | 964 cited tests | Observed in repository |
| [composition-edges](../src/ubiq/features/composition-edges.md#name) | partial | 4/6 skills with edges | Observed in repository |
| [criterion-scenarios](../src/ubiq/features/criterion-scenarios.md#name) | observed | 2 scenario files | Observed in repository |
| [cross-repository-composition](../src/ubiq/features/cross-repository-composition.md#name) | not applicable | 0 external references and dependencies | Ubiq owns its corpus and has no external reusable records; revisit when the first is needed. |
| [cut-frontmatter-values](../src/ubiq/features/cut-frontmatter-values.md#name) | unknown | not present | No use observed in files; criterion AC40 proves it with a scenario |
| [decision-records](../src/ubiq/features/decision-records.md#name) | observed | 46 decision records | Observed in repository |
| [feature-planning](../src/ubiq/features/feature-planning.md#name) | unknown | not present | No use observed in files; criterion AC7 proves it with a scenario |
| [field-links](../src/ubiq/features/field-links.md#name) | partial | 4/6 skill README memberships | Observed in repository |
| [field-refs](../src/ubiq/features/field-refs.md#name) | observed | 443 field references | Observed in repository |
| [frontmatter-schemas](../src/ubiq/features/frontmatter-schemas.md#name) | observed | 19 schemas | Observed in repository |
| [github-sync](../src/ubiq/features/github-sync.md#name) | observed | 598 synced records | Observed in repository |
| [glossary](../src/ubiq/features/glossary.md#name) | observed | 155 terms | Observed in repository |
| [graph-blocks](../src/ubiq/features/graph-blocks.md#name) | observed | 2 files with graph blocks | Observed in repository |
| [id-references](../src/ubiq/features/id-references.md#name) | observed | 10 ID references | Observed in repository |
| [markdown-references](../src/ubiq/features/markdown-references.md#name) | observed | 787 Markdown references | Observed in repository |
| [mermaid-accessibility](../src/ubiq/features/mermaid-accessibility.md#name) | unknown | not present | No use observed in files; criterion AC28 proves it with a scenario |
| [met-at-backfill](../src/ubiq/features/met-at-backfill.md#name) | unknown | not present | No use observed in files; criterion AC30 proves it with a scenario |
| [no-code-checks](../src/ubiq/features/no-code-checks.md#name) | unknown | not present | No use observed in files; criterion AC16 proves it with a scenario |
| [overlap](../src/ubiq/features/overlap.md#name) | unknown | not present | No use observed in files; criterion AC17 proves it with a scenario |
| [overlays](../src/ubiq/features/overlays.md#name) | observed | 7 overlay sources | Observed in repository |
| [plan-records](../src/ubiq/features/plan-records.md#name) | observed | 20 plan records | Observed in repository |
| [query](../src/ubiq/features/query.md#name) | observed | 4 records | Observed in repository |
| [record-graphs](../src/ubiq/features/record-graphs.md#name) | observed | 4 records | Observed in repository |
| [repeated-steps](../src/ubiq/features/repeated-steps.md#name) | unknown | not present | No use observed in files; criterion AC39 proves it with a scenario |
| [restated-values](../src/ubiq/features/restated-values.md#name) | observed | 5 restated-value rules, 0 W008 warnings | Observed in repository |
| [scope-review](../src/ubiq/features/scope-review.md#name) | observed | 1 CI scope-review steps | Observed in repository |
| [step-pr-drift](../src/ubiq/features/step-pr-drift.md#name) | unknown | not present | No use observed in files; criterion AC29 proves it with a scenario |
| [support-matrix](../src/ubiq/features/support-matrix.md#name) | observed | present | Observed in repository |
| [symbol-records](../src/ubiq/features/symbol-records.md#name) | observed | 5 symbol coverage rules | Observed in repository |
| [table-keys](../src/ubiq/features/table-keys.md#name) | observed | 31 files with keyed tables | Observed in repository |
| [tracking-fields](../src/ubiq/features/tracking-fields.md#name) | observed | 292 tracked records | Observed in repository |
| [typed-coverage](../src/ubiq/features/typed-coverage.md#name) | observed | all 208 typed files | Observed in repository |
| [vale-export](../src/ubiq/features/vale-export.md#name) | unknown | not present | No use observed in files; criterion AC37 proves it with a scenario |

Counts are as of the last `ubiq adoption --write`. `ubiq check` flags a changed status or scope, not a changed count. "unknown" means the repository's files show no use, not that the feature is unused: a criterion that cites a scenario is proved by that scenario.
<!-- ubiq:adoption:end -->
