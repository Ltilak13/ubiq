# ubiq

**Make your repo's rules checkable.**

“This word has one meaning.” “This record needs an owner.” “This skill uses
those instructions.” Your project depends on rules like these.

Ubiq checks the definitions, record fields, and links you register. When
something breaks, it reports where to fix it. Run it locally or on every pull
request, so people and agents can catch mistakes before they spread.

## How it works

1. **Define** a term or a rule for your records.
2. **Connect** it to the files it applies to.
3. **Check** changes with `ubiq check` locally or in CI.

| Your rule | What ubiq catches |
| --- | --- |
| A linked word has one definition. | Missing or ambiguous names. |
| Every task record needs an owner. | A missing field, when your schema requires it. |
| A skill uses shared instructions. | Broken include links, include cycles, or missing part inputs. |

You and your agents decide what the rules should be. Ubiq checks the structure
you declare; it cannot judge whether the prose is true or run your agents.
The checks need no AI model.

## Start with your agent

Use the [apply-ubiq skill](skills/apply-ubiq/SKILL.md) to add ubiq to a project.
It walks through the setup with you:

1. Find the words and definitions your project already uses.
2. Resolve unclear meanings with you and add the checks.
3. Run `ubiq check` and add it to your automated checks.

Ask your agent:

> Read the [apply-ubiq instructions](skills/apply-ubiq/SKILL.md) and follow them
> for this project. Keep existing source files intact. Ask me about unclear terms.

### Install the skills

Install these skills, plus the shared `references` directory, together from the same Ubiq revision:

<!-- ubiq:readme:start -->
- **apply-ubiq**: [Wire ubiq into a repo (glossary, overlays, delimiters, catalogs, and CI) without editing files the repo already owns.](skills/apply-ubiq/SKILL.md#description)
- **compose-ubiq**: [Refactor repeated skill text into shared parts and declared edges, using ubiq's overlap report and composition checks as the baseline and the proof.](skills/compose-ubiq/SKILL.md#description)
- **maintain-ubiq**: [Keep a ubiq-wired repo healthy by fixing failing references, linking unlinked mentions, reviewing orphans, proposing new glossary terms, and reporting repeated skill text for compose-ubiq.](skills/maintain-ubiq/SKILL.md#description)
- **track-work**: [Add, schedule, or finish work in a repository whose issues ubiq mirrors from records, writing each criterion's proof before the work so CI proves and closes it.](skills/track-work/SKILL.md#description)
- **upgrade-ubiq**: [Upgrade ubiq pins and installed skills, resolve compatibility changes, and assess new capabilities against a repository's needs.](skills/upgrade-ubiq/SKILL.md#description)
<!-- ubiq:readme:end -->

Copy or link the complete directories from `skills/` into one
skill root, keeping their names and subdirectories. For example:

```text
<skill-root>/
  apply-ubiq/
    SKILL.md
    references/
      schema-validation.md
  compose-ubiq/
    SKILL.md
  references/
    domain-review.md
    schema-workflow.md
    validate-changes.md
  maintain-ubiq/
    SKILL.md
  track-work/
    SKILL.md
  upgrade-ubiq/
    SKILL.md
    examples/
      upgrade-report.md
```

The skills link to the shared workflow in `references/`. Keep all six directories as siblings when
installing or upgrading. A standalone copy of `SKILL.md` is incomplete.
Installing the CLI alone does not install the skills.

You can also give your agent this checkout and ask it to follow the linked
instructions directly.

When the project changes, use [maintain-ubiq](skills/maintain-ubiq/SKILL.md) to
find new terms, repair references, and check the result. In a skill repository,
[compose-ubiq](skills/compose-ubiq/SKILL.md) turns repeated text into shared parts when you ask for a refactor.

Changing ubiq versions? Use [upgrade-ubiq](skills/upgrade-ubiq/SKILL.md) to update pins and skills,
check compatibility, and assess useful new features. Maintenance routes there when versions need attention.

Prefer to do it yourself? Follow the steps below.

## Quick start with the CLI

You need Python 3.10 or later and Git. Run these commands in a terminal.

### 1. Install ubiq

```bash
python -m pip install 'git+https://github.com/Ltilak13/ubiq.git@v0.16.1'
```

### 2. Open your project and start

Replace `/path/to/your/project` with your project's folder.

```bash
cd /path/to/your/project
ubiq init
ubiq check
```

`init` creates the configuration. It keeps your existing source files intact.
Review the files it finds. If you already have `ubiq.yaml`, skip `init`.

### 3. Give a word a home

Create `.ubiq/glossary/session.md` with this text:

```markdown
---
term: session
---

A period of play.
```

This is a definition: a name at the top, its meaning below.

### 4. Use the word in your docs

Add this line to your project's `README.md`:

```markdown
Start a [session](.ubiq/glossary/session.md).
```

Then check it:

```bash
ubiq check
```

A passing check reports `0 errors`. Your link has a home.

### 5. See it catch a mistake

Change the link's destination from `session.md` to `sesion.md`. Run `ubiq check`
again. It reports `E002` at the broken reference. Fix the spelling and check again.

That's the same check you can run on every pull request.

## Keep your docs connected

| I want to… | Run this |
| --- | --- |
| Check references | `ubiq check` |
| List defined words | `ubiq terms` |
| Find uses of a word | `ubiq refs session` |
| Find possible new words | `ubiq candidates` |
| See why a file is included | `ubiq explain` |
| See what a change affects | `ubiq impact --since main` |
| Summarize new and resolved findings | `ubiq compare --since main --markdown` |
| Measure typed metadata coverage | `ubiq coverage` |
| Select declared records with source evidence | `ubiq query --kind KIND --json` |

For automated checks, use the [GitHub Action](action.yml) or the
[pre-commit hook](.pre-commit-hooks.yaml). The
[setup skill](skills/apply-ubiq/SKILL.md) helps wire them into your project.

## Runnable example

The [inventory example](examples/inventory/README.md) connects ubiq requirements to Drizzle contracts, Zod validation, and Gherkin acceptance tests.

## Go further

Keep the first setup small. Add these when your project needs them:

- [Repository discovery](docs/guide.md#repository-groups-and-schemas): find existing files and definitions.
- [Schema validation](docs/schema-validation.md): check required fields and relationships between records.
- [Composable skills](docs/guide.md#composable-skills): share instructions, inspect dependencies, and find repeated text.
- [Typed queries](docs/query.md): record selection, evidence, and relationship queries such as `--outgoing --relation verified_by`.
- [Full guide](docs/guide.md): setup choices, reference rules, configuration, and all commands.
- [Contributing checks](docs/guide.md#pr-validation): test a change to ubiq itself.
- [Specification](docs/spec.md): exact rules and error codes.

## Feature adoption

<!-- ubiq:adoption:start -->
| Feature | Status | Scope | Reason |
| --- | --- | --- | --- |
| [adoption-scorecard](src/ubiq/features/adoption-scorecard.md#name) | observed | — | Observed in repository |
| [catalogs](src/ubiq/features/catalogs.md#name) | observed | — | Observed in repository |
| [change-review](src/ubiq/features/change-review.md#name) | observed | — | Observed in repository |
| [cited-tests](src/ubiq/features/cited-tests.md#name) | observed | — | Observed in repository |
| [composition-edges](src/ubiq/features/composition-edges.md#name) | partial | 5/7 skills with edges | Observed in repository |
| [criterion-scenarios](src/ubiq/features/criterion-scenarios.md#name) | observed | — | Observed in repository |
| [cross-repository-composition](src/ubiq/features/cross-repository-composition.md#name) | not applicable | — | Ubiq owns its corpus and has no external reusable records; revisit when the first is needed. |
| [decision-records](src/ubiq/features/decision-records.md#name) | observed | — | Observed in repository |
| [feature-planning](src/ubiq/features/feature-planning.md#name) | unknown | — | No use observed |
| [field-links](src/ubiq/features/field-links.md#name) | partial | 5/7 skill README memberships | Observed in repository |
| [field-refs](src/ubiq/features/field-refs.md#name) | observed | — | Observed in repository |
| [frontmatter-schemas](src/ubiq/features/frontmatter-schemas.md#name) | observed | — | Observed in repository |
| [github-sync](src/ubiq/features/github-sync.md#name) | observed | — | Observed in repository |
| [glossary](src/ubiq/features/glossary.md#name) | observed | — | Observed in repository |
| [graph-blocks](src/ubiq/features/graph-blocks.md#name) | observed | — | Observed in repository |
| [id-references](src/ubiq/features/id-references.md#name) | observed | — | Observed in repository |
| [markdown-references](src/ubiq/features/markdown-references.md#name) | observed | — | Observed in repository |
| [mermaid-accessibility](src/ubiq/features/mermaid-accessibility.md#name) | unknown | — | No use observed |
| [met-at-backfill](src/ubiq/features/met-at-backfill.md#name) | unknown | — | No use observed |
| [no-code-checks](src/ubiq/features/no-code-checks.md#name) | unknown | — | No use observed |
| [overlap](src/ubiq/features/overlap.md#name) | unknown | — | No use observed |
| [overlays](src/ubiq/features/overlays.md#name) | observed | — | Observed in repository |
| [plan-records](src/ubiq/features/plan-records.md#name) | observed | — | Observed in repository |
| [query](src/ubiq/features/query.md#name) | observed | — | Observed in repository |
| [record-graphs](src/ubiq/features/record-graphs.md#name) | observed | — | Observed in repository |
| [restated-values](src/ubiq/features/restated-values.md#name) | observed | 0 W008 warnings | Observed in repository |
| [step-pr-drift](src/ubiq/features/step-pr-drift.md#name) | unknown | — | No use observed |
| [support-matrix](src/ubiq/features/support-matrix.md#name) | observed | — | Observed in repository |
| [symbol-records](src/ubiq/features/symbol-records.md#name) | observed | — | Observed in repository |
| [tracking-fields](src/ubiq/features/tracking-fields.md#name) | observed | — | Observed in repository |
| [typed-coverage](src/ubiq/features/typed-coverage.md#name) | observed | all typed files | Observed in repository |
<!-- ubiq:adoption:end -->
