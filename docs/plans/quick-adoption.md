---
name: quick-adoption
status: active
priority: P2
steps:
  gherkin-lazy-import:
    requires: []
    advances:
      - {goal: quick-adoption-goal, criterion: AC3}
  gherkin-extra-metadata:
    requires: [gherkin-lazy-import]
    advances:
      - {goal: quick-adoption-goal, criterion: AC3}
  pypi-publish-job:
    requires: [gherkin-extra-metadata]
    advances:
      - {goal: quick-adoption-goal, criterion: AC3}
  apply-green-before-domain:
    requires: []
    advances:
      - {goal: quick-adoption-goal, criterion: AC2}
  maintain-short-upgrade:
    requires: []
    advances:
      - {goal: quick-adoption-goal, criterion: AC2}
  readme-one-sentence:
    requires: []
    advances:
      - {goal: quick-adoption-goal, criterion: AC4}
  first-finding-demo:
    requires: []
    advances:
      - {goal: quick-adoption-goal, criterion: AC4}
  demo-in-ci:
    requires: [first-finding-demo]
    advances:
      - {goal: quick-adoption-goal, criterion: AC4}
  first-check-budget:
    requires: []
    advances:
      - {goal: quick-adoption-goal, criterion: AC5}
---

# Plan: quick adoption

Steps toward the [quick adoption goal](../goals/quick-adoption-goal.md), AC1 to AC5.
Each step is one change that can merge on its own once the steps it requires have.

## Stacks

No step here waits on a decision, so agents can build them in parallel. Every step that waits on
no other step branches from `…-plan`, the branch that holds this record, until the plan merges. Three of them wait on one step each:
`gherkin-extra-metadata` and then
`pypi-publish-job` stack on `gherkin-lazy-import`, and `demo-in-ci` stacks on
`first-finding-demo`. The steps toward AC1 wait on a
decision and are added to this plan in that decision's pull request.

## Proof

A step gets its `branch`, `base`, `pr`, and `checks` in the pull request that starts it. A step
that names a branch and no tests warns with W017, and `ubiq check` reports E020 for a
citation that names no test ([track-work](../../skills/track-work/SKILL.md)), so the frontmatter
holds only `requires` and `advances` until then. Each step below lists its planned branch,
base, and tests. The implementer writes each test first, watches it fail, and then copies the
planned `branch`, `base`, and `checks` into the step with the `pr`. Branches are
`claude/jolly-bell-2izsxv-NAME`.

## Step map

<!-- ubiq:map preset=plan-prerequisites base=453c829c1b01 -->
```mermaid
flowchart LR
  accTitle: Which quick-adoption steps wait on which?
  accDescr {
    quick-adoption has 9 steps.
    No prerequisites: apply-green-before-domain, first-check-budget, first-finding-demo, gherkin-lazy-import, maintain-short-upgrade and readme-one-sentence.
    demo-in-ci waits on first-finding-demo.
    gherkin-extra-metadata waits on gherkin-lazy-import.
    pypi-publish-job waits on gherkin-extra-metadata.
    Nothing waits on apply-green-before-domain, demo-in-ci, first-check-budget, maintain-short-upgrade, pypi-publish-job and readme-one-sentence.
  }
  step_1["apply-green-before-domain"]
  step_2["demo-in-ci"]
  step_3["first-check-budget"]
  step_4["first-finding-demo"]
  step_5["gherkin-extra-metadata"]
  step_6["gherkin-lazy-import"]
  step_7["maintain-short-upgrade"]
  step_8["pypi-publish-job"]
  step_9["readme-one-sentence"]
  step_4 --> step_2
  step_6 --> step_5
  step_5 --> step_8
```
<!-- /ubiq:map -->

## Planned branches

Each branch name starts with `claude/jolly-bell-2izsxv` (shown as `…`).

| Step | Branch | Base |
| --- | --- | --- |
| `gherkin-lazy-import` | `…-gherkin-lazy-import` | `…-plan` |
| `gherkin-extra-metadata` | `…-gherkin-extra-metadata` | `…-gherkin-lazy-import` |
| `pypi-publish-job` | `…-pypi-publish-job` | `…-gherkin-extra-metadata` |
| `apply-green-before-domain` | `…-apply-green-before-domain` | `…-plan` |
| `maintain-short-upgrade` | `…-maintain-short-upgrade` | `…-plan` |
| `readme-one-sentence` | `…-readme-one-sentence` | `…-plan` |
| `first-finding-demo` | `…-first-finding-demo` | `…-plan` |
| `demo-in-ci` | `…-demo-in-ci` | `…-first-finding-demo` |
| `first-check-budget` | `…-first-check-budget` | `…-plan` |

## Steps

### `gherkin-lazy-import`

Every module that imports the Gherkin parser loads it through one helper. When the parser is missing, the helper fails with a message that names `pip install 'ubiq[gherkin]'`. `ubiq check` without feature records runs without the parser.

Planned checks:

- `tests/test_packaging.py::test_scenario_commands_name_the_gherkin_extra_when_missing`
- `tests/test_packaging.py::test_check_runs_without_gherkin`

### `gherkin-extra-metadata`

Move `gherkin-official` to `[project.optional-dependencies] gherkin`, add it to `dev`, make CI and the dogfood jobs install it, and name the extra in the install docs through the release-docs script. The package job installs the wheel without it.

Planned checks:

- `tests/test_packaging.py::test_core_install_has_no_gherkin_dependency`
- `tests/test_packaging.py::test_dev_extra_includes_the_gherkin_extra`
- `tests/test_release_docs.py::test_install_docs_name_the_gherkin_extra`

### `pypi-publish-job`

The release workflow gets a trusted-publishing job in a protected `pypi` environment, built from the checked wheel. It does nothing until the owner reserves the name and configures the publisher. The upload and the pins that name PyPI wait on the owner.

Planned checks:

- `tests/test_release_workflow.py::test_release_publishes_the_built_distribution_after_checks`
- `tests/test_release_workflow.py::test_publish_job_uses_trusted_publishing_and_no_token`

### `apply-green-before-domain`

apply-ubiq reaches a passing `ubiq check` and adds CI, including `ubiq compare --since BASE`, before the domain decisions, which become a later step.

Planned checks:

- `tests/test_skill_procedures.py::test_apply_ubiq_adds_ci_before_domain_review`
- `tests/test_skill_procedures.py::test_apply_ubiq_names_ubiq_compare_in_ci`

### `maintain-short-upgrade`

maintain-ubiq gets a patch and minor path: bump the pins, run `ubiq check`, read the release-note headings, stop. The full procedure stays for a major upgrade.

Planned checks:

- `tests/test_skill_procedures.py::test_maintain_ubiq_has_a_patch_and_minor_path`
- `tests/test_skill_procedures.py::test_maintain_ubiq_keeps_the_full_procedure_for_major`

### `readme-one-sentence`

The README opens with one sentence that says what ubiq does.

Planned checks:

- `tests/test_readme.py::test_readme_opens_with_a_single_sentence_statement`

### `first-finding-demo`

`scripts/demo_first_finding.sh` makes a fresh repository, runs `ubiq init` and `ubiq check`, and fails unless a finding prints within 60 seconds. The README links it.

Planned checks:

- `tests/test_first_finding_demo.py::test_a_fresh_repository_reaches_a_finding`
- `tests/test_first_finding_demo.py::test_the_readme_links_the_demo`

### `demo-in-ci`

A job of the required CI workflow runs the demo script.

Planned checks:

- `tests/test_adoption_workflow.py::test_ci_runs_the_first_finding_demo`

### `first-check-budget`

A fixture-repository test runs `ubiq init` and `ubiq check` and fails over 2 commands to the first passing check. It writes the elapsed time to the job summary and gates nothing on it.

Planned checks:

- `tests/test_adoption_budget.py::test_first_passing_check_within_two_commands`
- `tests/test_adoption_budget.py::test_elapsed_time_is_reported_and_not_gated`

## Waiting on the owner

- AC3, upload to PyPI. Only the owner can reserve the `ubiq` name on PyPI and set up trusted
  publishing for the release workflow. `pypi-publish-job` prepares the workflow and stops
  there. Switching the install docs and `scripts/check_release_docs.py` to `pip install ubiq==X`
  needs a first published release, so no step exists for it yet. AC3 stays unmet until then.
