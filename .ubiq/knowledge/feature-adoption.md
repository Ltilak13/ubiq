# Ubiq feature adoption

Which shipped ubiq features this repository uses on itself, and why it does not use the rest.
Downstream repositories adopt a feature after ubiq does. Re-run `ubiq plan --next` and
`ubiq plan --next --used <names>` when shipping a feature and update this table in the same pull request. Status defaults to shipped.
Each shipped feature needs an adopted or not applicable status and nonempty evidence or rationale.
Reviewers confirm the evidence; the inventory test checks completeness, uniqueness, and disposition.
The release workflow runs pytest against the source before pushing new release refs.
Feature names are references, so renaming a feature record fails `ubiq check` here.

The evidence comes from `ubiq plan --next`, `ubiq check`, `ubiq overlap`, `ubiq candidates`,
`ubiq compare --since origin/main`, and `ubiq coverage`.

| Feature | Status | Evidence or rationale |
| --- | --- | --- |
| [[feature:glossary]] | adopted | Glossary rules in `ubiq.yaml`. |
| [[feature:catalogs]] | adopted | `.ubiq/catalogs/skills.json` covers `skills/**/SKILL.md`. |
| [[feature:field-refs]] | adopted | `ref_fields: [uses, requires, routes]`. |
| [[feature:frontmatter-schemas]] | adopted | `schemas` bindings for goals, features, plans, decisions, and overlays. |
| [[feature:feature-planning]] | adopted | `ubiq plan --next` is the adoption check this table answers. |
| [[feature:github-sync]] | adopted | `sync.repo` and `.github/workflows/github-sync.yml`. |
| [[feature:criterion-scenarios]] | adopted | `docs/goals/composable-knowledge-goal.feature` accepts the criteria that set `scenario: true`. |
| [[feature:decision-records]] | adopted | Records in `docs/decisions/`. |
| [[feature:id-references]] | adopted | `id_patterns` in `ubiq.yaml`. Glossary records carry `id: UB-n` and `docs/spec.md` cites them; a mistyped id is E004. |
| [[feature:markdown-references]] | adopted | W007 is an error, and the `/` delimiter (`only_known`) resolves `/command` names. Ambiguity risk: `/` also appears in ordinary prose such as "read/query", so if a term or alias collides across namespaces, plain prose could become an ambiguity error. Not used: W002 `unlinked_mentions` (below). |
| [[feature:composition-edges]] | adopted | `edges.install`, `edges.route`, and `edges.drift` (W005) for skills, including a declared `routes` edge from `apply-ubiq` to `maintain-ubiq`. |
| [[feature:change-review]] | adopted | `.github/workflows/ci.yml` compares each pull request against its event base SHA in the job summary. |
| [[feature:cross-repository-composition]] | not applicable | Ubiq owns its corpus and has no external records; revisit when the first reusable external record is needed. Pinned upstream fixtures are test inputs. |
| [[feature:field-links]] | adopted | The README's skills list links each skill's `description` field (E013, an error by default). Other prose that restates a value from another record was searched for by hand; the only candidates were generated lists, which are already single-sourced. `ubiq plan --next` still lists it, because the planner only sees a configured `references.value` key (finding below). |
| [[feature:graph-blocks]] | adopted | `docs/guide.md` holds a generated `ubiq:graph` block for `apply-ubiq`; W009 reports it when the records change. The example in `docs/spec.md` is inside a fence and is not checked. The plan still lists it because it has no configuration key. |
| [[feature:no-code-checks]] | adopted | CI runs the published recipe against `examples/no-code-checks` with Ubiq, CUE, Vale, Cucumber and pre-commit; production contract authoring remains issue #113. |
| [[feature:overlap]] | adopted | The coverage job reports overlap in its advisory summary. |
| [[feature:overlays]] | adopted | `.ubiq/overlays/` for the three skills; they declare `routes` and `readme`. |
| [[feature:record-graphs]] | adopted | `.ubiq/knowledge/goal-governance.yaml` with `goal-governance.json`; `ubiq query --kind goal` reads it. |
| [[feature:query]] | adopted | The coverage job runs `ubiq query --kind goal` against the governed goal records. |
| [[feature:support-matrix]] | adopted | `.ubiq/support/*.md`, `requires-python`, the CI matrix, and the table in `docs/guide.md` (E017). |
| [[feature:tracking-fields]] | adopted | `issue`, `priority`, `pr`, `part_of` on features, goals, and plans. |
| [[feature:plan-records]] | adopted | Records in `docs/plans/`. |
| [[feature:symbol-records]] | adopted | `symbols.coverage` checks `sync.py`, `plan.py`, and `readmes.py` against their hand-written sidecars and tests. |
| [[feature:typed-coverage]] | adopted | `coverage` in `ubiq.yaml`, and the `coverage` CI job with `--since`. |
| [[feature:restated-values]] | adopted | `restated_values` includes summaries; status words and issue and question numbers are excluded because they occur naturally in prose. W008 remains advisory. |

### Capabilities that are not features

| Capability | Used | Reason |
| --- | --- | --- |
| README memberships (E015) | yes | The three skills declare `readme: root` in their overlays and the README lists them in a managed section. Not used: `docs/decisions/README.md` (its list is generated with wiki-links, so field links need a generator option), and `docs/goals/README.md` while `docs/features.md` manages three adoption checks using feature overlays. Goal records have no display field. |
| Unlinked mentions (W002) | no | `unlinked_mentions: warn` reports hundreds of warnings, mostly the plain word "record". It is off by default and a section-by-section linking pass is churn with no check behind it. |
| `ubiq candidates` | on demand | The candidates are package, tool, and file names, not vocabulary. |
| `ubiq coverage` | yes | Every typed file is covered, in CI. |

### Friction the adoption exposed

- **Per-record cost of E015.** A membership is one `readme` value per record, so a record whose frontmatter ubiq does not own, or a schema that forbids extra fields (goals), needs an overlay or a schema change. Every feature record would need an overlay for one list. A `readme` default on a glossary rule, with record and overlay values winning, would cut that to one line. It is a new configuration key and precedence rule, so it is proposed, not added.
- **Generated lists and field links.** `ubiq decisions --write` emits `[[decision:x]]`, so the decisions README cannot be a managed section. An opt-in setting for field-link output would let it be one.
- **`ubiq plan --next` cannot see use without a key.** `field-links`, `graph-blocks`, `record-graphs`, `query`, and `overlap` are in use or run on demand but have no `ubiq.yaml` key (field links need `references.value` set, which changes nothing), so the plan keeps listing them. Only `--used` on the command line records it. A `features.used` list in `ubiq.yaml` would let the repository say so once.
- **W008 and W009 are warnings only.** `references.<kind>.severity` covers reference kinds, but W008 (restated value) and W009 (stale graph block) have no severity setting, so neither fails `ubiq check` or CI. A per-code severity setting would let a repository gate them.
- **W007 does not gate vendored text.** Raising it to an error was checked against the `ai` maintenance branch: no W007 appeared, because links in text that resolves outside the repository are never in scope. The pre-existing guarantee now has a test.
- **Drift needs the skill to name its callees.** With `edges.drift` on, a declared `uses` edge fails W005 when the skill's own text never names the target, even if the shared part it links does. Two skills needed edits to name `/domain-modeling` and `/validate-change`; downstream skills copied from upstream will need the same or an overlay `uses` that matches their text.
