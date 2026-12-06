# Feature adoption

`ubiq adoption --write` generates the table below from this repository, and
`ubiq check` fails when it is stale. Do not edit it by hand.

<!-- ubiq:adoption:start -->
**31 shipped features:** 22 observed, 2 partial, 1 not applicable, 6 unknown.

| Feature | Status | Measured | Reason |
| --- | --- | --- | --- |
| [adoption-scorecard](../src/ubiq/features/adoption-scorecard.md#name) | observed | present | Observed in repository |
| [catalogs](../src/ubiq/features/catalogs.md#name) | observed | 4 catalog references | Observed in repository |
| [change-review](../src/ubiq/features/change-review.md#name) | observed | 1 CI compare steps | Observed in repository |
| [cited-tests](../src/ubiq/features/cited-tests.md#name) | observed | 207 cited tests | Observed in repository |
| [composition-edges](../src/ubiq/features/composition-edges.md#name) | partial | 4/6 skills with edges | Observed in repository |
| [criterion-scenarios](../src/ubiq/features/criterion-scenarios.md#name) | observed | 2 scenario files | Observed in repository |
| [cross-repository-composition](../src/ubiq/features/cross-repository-composition.md#name) | not applicable | 0 external references and dependencies | Ubiq owns its corpus and has no external reusable records; revisit when the first is needed. |
| [decision-records](../src/ubiq/features/decision-records.md#name) | observed | 16 decision records | Observed in repository |
| [feature-planning](../src/ubiq/features/feature-planning.md#name) | unknown | not present | No use observed |
| [field-links](../src/ubiq/features/field-links.md#name) | partial | 4/6 skill README memberships | Observed in repository |
| [field-refs](../src/ubiq/features/field-refs.md#name) | observed | 172 field references | Observed in repository |
| [frontmatter-schemas](../src/ubiq/features/frontmatter-schemas.md#name) | observed | 15 schemas | Observed in repository |
| [github-sync](../src/ubiq/features/github-sync.md#name) | observed | 265 synced records | Observed in repository |
| [glossary](../src/ubiq/features/glossary.md#name) | observed | 100 terms | Observed in repository |
| [graph-blocks](../src/ubiq/features/graph-blocks.md#name) | observed | 2 files with graph blocks | Observed in repository |
| [id-references](../src/ubiq/features/id-references.md#name) | observed | 10 ID references | Observed in repository |
| [markdown-references](../src/ubiq/features/markdown-references.md#name) | observed | 240 Markdown references | Observed in repository |
| [mermaid-accessibility](../src/ubiq/features/mermaid-accessibility.md#name) | unknown | not present | No use observed |
| [met-at-backfill](../src/ubiq/features/met-at-backfill.md#name) | unknown | not present | No use observed |
| [no-code-checks](../src/ubiq/features/no-code-checks.md#name) | unknown | not present | No use observed |
| [overlap](../src/ubiq/features/overlap.md#name) | unknown | not present | No use observed |
| [overlays](../src/ubiq/features/overlays.md#name) | observed | 7 overlay sources | Observed in repository |
| [plan-records](../src/ubiq/features/plan-records.md#name) | observed | 7 plan records | Observed in repository |
| [query](../src/ubiq/features/query.md#name) | observed | 4 records | Observed in repository |
| [record-graphs](../src/ubiq/features/record-graphs.md#name) | observed | 4 records | Observed in repository |
| [restated-values](../src/ubiq/features/restated-values.md#name) | observed | 5 restated-value rules, 0 W008 warnings | Observed in repository |
| [step-pr-drift](../src/ubiq/features/step-pr-drift.md#name) | unknown | not present | No use observed |
| [support-matrix](../src/ubiq/features/support-matrix.md#name) | observed | present | Observed in repository |
| [symbol-records](../src/ubiq/features/symbol-records.md#name) | observed | 3 symbol coverage rules | Observed in repository |
| [tracking-fields](../src/ubiq/features/tracking-fields.md#name) | observed | 121 tracked records | Observed in repository |
| [typed-coverage](../src/ubiq/features/typed-coverage.md#name) | observed | all 138 typed files | Observed in repository |

Counts are as of the last `ubiq adoption --write`. `ubiq check` flags a changed status or scope, not a changed count.
<!-- ubiq:adoption:end -->
