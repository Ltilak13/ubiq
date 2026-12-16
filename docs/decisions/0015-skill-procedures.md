---
name: skill-procedures
question: 151
status: accepted
decided: 2026-12-05
by: Lucas accepted it in the 2026-12-05 design review
built: false
options: [a mirror overlay under .ubiq/overlays for each script's contract, a sidecar beside each script, extra keys in SKILL.md frontmatter]
outcome:
  - Script contracts live in the mirror overlay under `.ubiq/overlays/`, where `ubiq init` already places them. No sidecar goes beside a script, and SKILL.md frontmatter keeps only the keys that agent harnesses read.
  - "A script record has the entry shape of `.ubiq/schemas/symbol.yaml`: `params`, `result`, and `errors` as JSON Schema, plus `form`, `scenarios`, and `feature`."
  - The first shared artifact is the Copilot request procedure, `request-copilot-review`, with its script `lookup-copilot-review.sh` and its test.
  - The script's effect shell, which makes the `gh api` calls and returns the exit codes, is `bound`. Its selection and verdict rules are `interpreted`. Its usage line and argument guards are `generated` from `params` once a shell generator exists.
  - A SKILL.md step with a `Done:` check becomes an `interpreted` step, listed by its heading in the skill's overlay. Its English, the `Done:` line included, stays in SKILL.md.
  - Each `.test.sh` case becomes one `.feature` scenario beside its overlay record. The `gh` and `git` mocks become bound Given steps.
---

# Records for skill scripts and procedures

The [markdown compiler direction](../research/markdown-compiler.md#direction)
gives each function a `form`, defined in its
[depth and evidence](../research/markdown-compiler.md#depth-and-evidence)
section. [Decision 0009](0009-function-forms.md) uses the same vocabulary. This record
applies it to the scripts and procedures in `Ltilak13/ai`, which this step
read without editing. The [composable skills](../guide.md#composable-skills)
rules still hold: a shared part is a record that skills include by link.

## Overlay, not sidecar

A script's record could sit in the mirror overlay, or in a sidecar beside the
script. The overlay wins for three reasons.

- Installers copy skill directories. A sidecar would be installed into every
  harness, but no agent reads it at run time. The procedure text already names
  each script, its arguments, and its exit codes.
- `ubiq init` already writes script records in the mirror overlay, and
  `.ubiq/catalogs/repository-assets.json` lists them by id.
- The same-stem sidecar that [Python symbol records](../spec.md#python-symbol-records)
  use follows from `symbols.coverage`, which selects Python modules only. It is
  not a rule for scripts.

SKILL.md keeps its frontmatter. The extra metadata goes in the overlay, as
`uses` and `routes` already do.

## Forms of the scripts

| Script | Form | Why |
| --- | --- | --- |
| `lookup-copilot-review.sh`, effect shell | `bound` | The `gh api` calls and the exit codes are the boundary that a test checks. |
| `lookup-copilot-review.sh`, selection and verdict | `interpreted` | It picks the submitted review for a head SHA and derives a verdict from its body. The regression test for pending precedence is a decision rule, so a reference model can check it. |
| Usage line and argument guards | `generated` | They follow from `params`. Until a shell generator exists, ubiq checks them against `params`. |
| `fetch-copilot-summary.sh`, `fetch-review-threads.sh` | `bound` | Thin `gh api` wrappers. They have no decision rule to model. |
| `git-slice-snapshot.sh` | `bound` | Its only branch is the repository guard, and it has no test. It is bound by default, not for its logic. |

The issue called `lookup-copilot-review.sh` a thin wrapper. It is not one:
it has 100 lines of `jq` selection and verdict logic. The thin wrappers are the
two `fetch-` scripts. The effect shell and the pure rules are one script for now,
and a later step may split them, as the
[markdown compiler direction](../research/markdown-compiler.md#architecture)
suggests for modules with a pure core.

## Procedures and steps

`request-copilot-review` is a procedure of three steps and four statuses.
Agents run it, and nothing ships from it, so its form is `interpreted`. A
reference model can check that each status follows from one step, and that
`requested` needs a successful request.

The steps of SKILL.md with a `Done:` check become `interpreted` steps, listed by
heading in the skill's overlay. There are 51 such lines across 16 skills in
`Ltilak13/ai`. The `Done:` text stays in SKILL.md, because that file is its one
home. The record holds the order and the edges, and it does not copy the check.
A check that names a command or a record can be checked mechanically. The rest
are judgment.

## Tests as scenarios

`lookup-copilot-review.test.sh` has seven cases, each introduced by a `# ---` comment. Each
becomes one scenario, tagged with the record. The feature file sits beside the
overlay record, as `docs/plans/frontmatter-tracking.feature` sits beside its plan.
Step phrases belong to the function's record, per
[decision 0007](0007-record-owned-phrases.md). Scenarios run under pytest-bdd,
per [decision 0002](0002-gherkin-binding.md).

A `.test.sh` file is removed only after its scenarios cover the same cases.

## Scope

Issue #151 asks that a script or procedure get a record when it has a reusable
contract, direct callers, or independently checked evidence. Nearly every
script in `Ltilak13/ai` meets one of the three, so the gate does not narrow the
set. This record therefore chooses a first batch and leaves the rest to their
own steps.

The first batch is `request-copilot-review` and `lookup-copilot-review.sh` with
its test. [#219](https://github.com/Ltilak13/ubiq/issues/219) gives the evidence:
`idea-to-pr` and `triage-pr-comments` both use the procedure, and its test checks
the review-selection rules. In #219's terms, the repeated token is "Copilot",
and the reusable unit is the procedure with its script.

## Not decided here

- The `id` form for a script. The `id` pattern in `symbol.yaml` is Python-shaped.
- The shell generator that writes the usage line and the argument guards.
- Splitting `lookup-copilot-review.sh` into an effect shell and a pure function.
  That changes code, so it is a later step.
- The runner for bash scenarios, and the order of the test migration, which
  [decision 0016](0016-gherkin-migration-order.md) sets (#143).
- Records for scripts beyond the first batch.
