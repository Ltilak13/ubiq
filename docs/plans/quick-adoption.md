---
name: quick-adoption
status: active
issue: 852
priority: P2
steps:
  decision-0031:
    requires: []
    branch: claude/jolly-bell-2izsxv-decision-0031
    base: claude/jolly-bell-2izsxv-plan
    pr: 839
    advances:
      - {goal: quick-adoption-goal, criterion: AC1}
  catalog-from-glob:
    requires: [decision-0031]
    branch: claude/jolly-bell-2izsxv-catalog-from-glob
    base: claude/jolly-bell-2izsxv-decision-0031
    pr: 846
    checks:
      - tests/test_catalogs.py::test_catalog_items_derive_from_a_glob
      - tests/test_catalogs.py::test_a_new_file_under_the_glob_needs_no_catalog_edit
      - tests/test_catalogs.py::test_a_glob_that_matches_no_file_is_an_error
      - tests/test_catalogs.py::test_a_hand_written_entry_adds_a_record_outside_the_glob
      - tests/test_catalogs.py::test_a_hand_written_entry_with_no_record_is_still_e006
      - tests/test_catalogs.py::test_a_matched_file_that_defines_no_record_is_e006
      - tests/test_catalogs.py::test_a_path_catalog_lists_every_matched_file
      - tests/test_catalogs.py::test_a_glob_catalog_takes_no_cover
      - tests/test_catalogs.py::test_a_catalog_needs_a_file_or_a_glob
    advances:
      - {goal: quick-adoption-goal, criterion: AC1}
  coverage-exclusions-by-glob:
    requires: [decision-0031]
    branch: claude/jolly-bell-2izsxv-coverage-exclusions-by-glob
    base: claude/jolly-bell-2izsxv-catalog-from-glob
    pr: 845
    checks:
      - tests/test_coverage.py::test_exclusion_globs_cover_new_files
      - tests/test_coverage.py::test_an_exclusion_glob_that_matches_no_registered_file_is_stale
      - tests/test_coverage.py::test_a_typed_record_under_an_exclusion_glob_is_still_covered
      - tests/test_coverage.py::test_a_source_entry_naming_a_typed_record_stays_a_conflict
      - tests/test_coverage.py::test_an_exclusion_entry_that_repeats_a_glob_is_reported
      - tests/test_coverage.py::test_an_exclusion_entry_outside_every_glob_stays_an_exception
      - tests/test_coverage.py::test_an_exclusion_entry_names_one_source_or_one_repository_relative_glob
      - tests/test_coverage.py::test_an_exclusion_glob_may_appear_once
    advances:
      - {goal: quick-adoption-goal, criterion: AC1}
  derive-install-list:
    requires: [decision-0031]
    branch: claude/jolly-bell-2izsxv-derive-install-list
    base: claude/jolly-bell-2izsxv-coverage-exclusions-by-glob
    pr: 844
    checks:
      - tests/test_skill_install.py::test_bundled_skills_follow_the_skill_glob
      - tests/test_skill_install.py::test_upgrade_ubiq_is_folded_into_maintain_ubiq
    advances:
      - {goal: quick-adoption-goal, criterion: AC1}
  skill-overlay-optional:
    requires: [catalog-from-glob]
    branch: claude/jolly-bell-2izsxv-skill-overlay-optional
    base: claude/jolly-bell-2izsxv-derive-install-list
    pr: 843
    checks:
      - tests/test_overlays.py::test_a_skill_without_an_overlay_is_listed_in_the_readme
    advances:
      - {goal: quick-adoption-goal, criterion: AC1}
  skill-add-budget:
    requires: [catalog-from-glob, coverage-exclusions-by-glob, derive-install-list, skill-overlay-optional]
    branch: claude/jolly-bell-2izsxv-skill-add-budget
    base: claude/jolly-bell-2izsxv-skill-overlay-optional
    pr: 842
    checks:
      - tests/test_adoption_budget.py::test_adding_a_skill_touches_at_most_two_files
    advances:
      - {goal: quick-adoption-goal, criterion: AC1}
      - {goal: quick-adoption-goal, criterion: AC5}
  gherkin-lazy-import:
    requires: []
    issue: 853
    branch: claude/jolly-bell-2izsxv-gherkin-lazy-import
    base: main
    pr: 864
    checks:
      - tests/test_packaging.py::test_scenario_commands_name_the_gherkin_extra_when_missing
      - tests/test_packaging.py::test_check_runs_without_gherkin
    advances:
      - {goal: quick-adoption-goal, criterion: AC3}
  gherkin-extra-metadata:
    requires: [gherkin-lazy-import]
    issue: 854
    branch: claude/jolly-bell-2izsxv-gherkin-extra-metadata
    base: claude/jolly-bell-2izsxv-gherkin-lazy-import
    pr: 863
    checks:
      - tests/test_packaging.py::test_core_install_has_no_gherkin_dependency
      - tests/test_packaging.py::test_dev_extra_includes_the_gherkin_extra
      - tests/test_packaging.py::test_ci_jobs_that_run_ubiq_check_install_the_gherkin_extra
      - tests/test_packaging.py::test_action_installs_the_gherkin_extra
      - tests/test_packaging.py::test_package_job_installs_the_wheel_without_the_extra
      - tests/test_release_docs.py::test_install_docs_name_the_gherkin_extra
      - tests/test_release_docs.py::test_updating_the_pin_keeps_the_extra_in_the_install_line
    advances:
      - {goal: quick-adoption-goal, criterion: AC3}
  pypi-publish-job:
    requires: [gherkin-extra-metadata]
    issue: 855
    branch: claude/jolly-bell-2izsxv-pypi-publish-job
    base: claude/jolly-bell-2izsxv-gherkin-extra-metadata
    pr: 862
    checks:
      - tests/test_release_workflow.py::test_release_publishes_the_built_distribution_after_checks
      - tests/test_release_workflow.py::test_publish_job_uses_trusted_publishing_and_no_token
    advances:
      - {goal: quick-adoption-goal, criterion: AC3}
  apply-green-before-domain:
    requires: []
    issue: 856
    branch: claude/jolly-bell-2izsxv-apply-green-before-domain
    base: main
    pr: 866
    checks:
      - tests/test_skill_procedures.py::test_apply_ubiq_adds_ci_before_domain_review
      - tests/test_skill_procedures.py::test_apply_ubiq_names_ubiq_compare_in_ci
    advances:
      - {goal: quick-adoption-goal, criterion: AC2}
  maintain-short-upgrade:
    requires: []
    issue: 857
    branch: claude/jolly-bell-2izsxv-maintain-short-upgrade
    base: claude/jolly-bell-2izsxv-apply-green-before-domain
    pr: 865
    checks:
      - tests/test_skill_procedures.py::test_maintain_ubiq_has_a_patch_and_minor_path
      - tests/test_skill_procedures.py::test_maintain_ubiq_keeps_the_full_procedure_for_major
    advances:
      - {goal: quick-adoption-goal, criterion: AC2}
  readme-one-sentence:
    requires: []
    issue: 858
    branch: claude/jolly-bell-2izsxv-readme-one-sentence
    base: main
    pr: 869
    checks:
      - tests/test_readme.py::test_readme_opens_with_a_single_sentence_statement
    advances:
      - {goal: quick-adoption-goal, criterion: AC4}
  first-finding-demo:
    requires: []
    issue: 859
    branch: claude/jolly-bell-2izsxv-first-finding-demo
    base: claude/jolly-bell-2izsxv-readme-one-sentence
    pr: 868
    checks:
      - tests/test_first_finding_demo.py::test_a_fresh_repository_reaches_a_finding
      - tests/test_first_finding_demo.py::test_the_demo_fails_when_no_finding_prints
      - tests/test_first_finding_demo.py::test_the_readme_links_the_demo
    advances:
      - {goal: quick-adoption-goal, criterion: AC4}
  demo-in-ci:
    requires: [first-finding-demo]
    issue: 860
    branch: claude/jolly-bell-2izsxv-demo-in-ci
    base: claude/jolly-bell-2izsxv-first-finding-demo
    pr: 867
    checks:
      - tests/test_adoption_workflow.py::test_ci_runs_the_first_finding_demo
    advances:
      - {goal: quick-adoption-goal, criterion: AC4}
  first-check-budget:
    requires: []
    issue: 861
    branch: claude/jolly-bell-2izsxv-first-check-budget
    base: main
    pr: 870
    checks:
      - tests/test_adoption_budget.py::test_first_passing_check_within_two_commands
      - tests/test_adoption_budget.py::test_elapsed_time_is_reported_and_not_gated
    advances:
      - {goal: quick-adoption-goal, criterion: AC5}
---

# Plan: quick adoption

Steps toward the [quick adoption goal](../goals/quick-adoption-goal.md), AC1 to AC5.
Each step is one change that can merge on its own once the steps it requires have.

## Stacks

- Stack A, on [decision 0031](../decisions/0031-glob-derived-registrations.md):
  `decision-0031` at the bottom, then `catalog-from-glob`, `coverage-exclusions-by-glob`,
  `derive-install-list`, `skill-overlay-optional`, and `skill-add-budget` on top, in that
  order ([stack policy](../agents/stacks.md#stack-policy)). The owner's merge of the decision
  accepts it. The stack builds on the plan's branch, `…-plan`, because the plan record lives there.
- Stack B, no decision: every other step stacks on `…-plan` or on the one step it waits on, so
  agents can build them in parallel. Three of them wait on one step each: `gherkin-extra-metadata`
  and then `pypi-publish-job` stack on `gherkin-lazy-import`, and `demo-in-ci` stacks on
  `first-finding-demo`.

## Proof

A step gets its `branch`, `base`, `pr`, and `checks` in the pull request that starts it. A step
that names a branch and no tests warns with W017, and `ubiq check` reports E020 for a
citation that names no test ([track-work](../../skills/track-work/SKILL.md)), so the frontmatter
holds only `requires` and `advances` until then. Each step below lists its planned branch,
base, and tests. The implementer writes each test first, watches it fail, and then copies the
planned `branch`, `base`, and `checks` into the step with the `pr`. Branches are
`claude/jolly-bell-2izsxv-NAME`.

## Step map

<!-- ubiq:map preset=plan-prerequisites base=cb92c91a0488 -->
```mermaid
flowchart LR
  accTitle: Which quick-adoption steps wait on which?
  accDescr {
    quick-adoption has 15 steps.
    No prerequisites: apply-green-before-domain, decision-0031, first-check-budget, first-finding-demo, gherkin-lazy-import, maintain-short-upgrade and readme-one-sentence.
    catalog-from-glob waits on decision-0031.
    coverage-exclusions-by-glob waits on decision-0031.
    demo-in-ci waits on first-finding-demo.
    derive-install-list waits on decision-0031.
    gherkin-extra-metadata waits on gherkin-lazy-import.
    pypi-publish-job waits on gherkin-extra-metadata.
    skill-add-budget waits on catalog-from-glob, coverage-exclusions-by-glob, derive-install-list and skill-overlay-optional.
    skill-overlay-optional waits on catalog-from-glob.
    Nothing waits on apply-green-before-domain, demo-in-ci, first-check-budget, maintain-short-upgrade, pypi-publish-job, readme-one-sentence and skill-add-budget.
    Implemented by pull requests: apply-green-before-domain (#866), catalog-from-glob (#846), coverage-exclusions-by-glob (#845), decision-0031 (#839), demo-in-ci (#867), derive-install-list (#844), first-check-budget (#870), first-finding-demo (#868), gherkin-extra-metadata (#863), gherkin-lazy-import (#864), maintain-short-upgrade (#865), pypi-publish-job (#862), readme-one-sentence (#869), skill-add-budget (#842) and skill-overlay-optional (#843).
  }
  step_1["apply-green-before-domain (#35;856)"]
  step_2["catalog-from-glob"]
  step_3["coverage-exclusions-by-glob"]
  step_4["decision-0031"]
  step_5["demo-in-ci (#35;860)"]
  step_6["derive-install-list"]
  step_7["first-check-budget (#35;861)"]
  step_8["first-finding-demo (#35;859)"]
  step_9["gherkin-extra-metadata (#35;854)"]
  step_10["gherkin-lazy-import (#35;853)"]
  step_11["maintain-short-upgrade (#35;857)"]
  step_12["pypi-publish-job (#35;855)"]
  step_13["readme-one-sentence (#35;858)"]
  step_14["skill-add-budget"]
  step_15["skill-overlay-optional"]
  pr_866["Pull request #35;866"]
  pr_846["Pull request #35;846"]
  pr_845["Pull request #35;845"]
  pr_839["Pull request #35;839"]
  pr_867["Pull request #35;867"]
  pr_844["Pull request #35;844"]
  pr_870["Pull request #35;870"]
  pr_868["Pull request #35;868"]
  pr_863["Pull request #35;863"]
  pr_864["Pull request #35;864"]
  pr_865["Pull request #35;865"]
  pr_862["Pull request #35;862"]
  pr_869["Pull request #35;869"]
  pr_842["Pull request #35;842"]
  pr_843["Pull request #35;843"]
  step_4 --> step_2
  step_4 --> step_3
  step_8 --> step_5
  step_4 --> step_6
  step_10 --> step_9
  step_9 --> step_12
  step_2 --> step_14
  step_3 --> step_14
  step_6 --> step_14
  step_15 --> step_14
  step_2 --> step_15
  step_1 -->|implemented by| pr_866
  step_2 -->|implemented by| pr_846
  step_3 -->|implemented by| pr_845
  step_4 -->|implemented by| pr_839
  step_5 -->|implemented by| pr_867
  step_6 -->|implemented by| pr_844
  step_7 -->|implemented by| pr_870
  step_8 -->|implemented by| pr_868
  step_9 -->|implemented by| pr_863
  step_10 -->|implemented by| pr_864
  step_11 -->|implemented by| pr_865
  step_12 -->|implemented by| pr_862
  step_13 -->|implemented by| pr_869
  step_14 -->|implemented by| pr_842
  step_15 -->|implemented by| pr_843
  click step_1 "https://github.com/Ltilak13/ubiq/issues/856"
  click step_5 "https://github.com/Ltilak13/ubiq/issues/860"
  click step_7 "https://github.com/Ltilak13/ubiq/issues/861"
  click step_8 "https://github.com/Ltilak13/ubiq/issues/859"
  click step_9 "https://github.com/Ltilak13/ubiq/issues/854"
  click step_10 "https://github.com/Ltilak13/ubiq/issues/853"
  click step_11 "https://github.com/Ltilak13/ubiq/issues/857"
  click step_12 "https://github.com/Ltilak13/ubiq/issues/855"
  click step_13 "https://github.com/Ltilak13/ubiq/issues/858"
  click pr_866 "https://github.com/Ltilak13/ubiq/pull/866"
  click pr_846 "https://github.com/Ltilak13/ubiq/pull/846"
  click pr_845 "https://github.com/Ltilak13/ubiq/pull/845"
  click pr_839 "https://github.com/Ltilak13/ubiq/pull/839"
  click pr_867 "https://github.com/Ltilak13/ubiq/pull/867"
  click pr_844 "https://github.com/Ltilak13/ubiq/pull/844"
  click pr_870 "https://github.com/Ltilak13/ubiq/pull/870"
  click pr_868 "https://github.com/Ltilak13/ubiq/pull/868"
  click pr_863 "https://github.com/Ltilak13/ubiq/pull/863"
  click pr_864 "https://github.com/Ltilak13/ubiq/pull/864"
  click pr_865 "https://github.com/Ltilak13/ubiq/pull/865"
  click pr_862 "https://github.com/Ltilak13/ubiq/pull/862"
  click pr_869 "https://github.com/Ltilak13/ubiq/pull/869"
  click pr_842 "https://github.com/Ltilak13/ubiq/pull/842"
  click pr_843 "https://github.com/Ltilak13/ubiq/pull/843"
```

**Open the records**

- [apply-green-before-domain (#856)](https://github.com/Ltilak13/ubiq/issues/856)
- [demo-in-ci (#860)](https://github.com/Ltilak13/ubiq/issues/860)
- [first-check-budget (#861)](https://github.com/Ltilak13/ubiq/issues/861)
- [first-finding-demo (#859)](https://github.com/Ltilak13/ubiq/issues/859)
- [gherkin-extra-metadata (#854)](https://github.com/Ltilak13/ubiq/issues/854)
- [gherkin-lazy-import (#853)](https://github.com/Ltilak13/ubiq/issues/853)
- [maintain-short-upgrade (#857)](https://github.com/Ltilak13/ubiq/issues/857)
- [pypi-publish-job (#855)](https://github.com/Ltilak13/ubiq/issues/855)
- [readme-one-sentence (#858)](https://github.com/Ltilak13/ubiq/issues/858)
- [Pull request #866](https://github.com/Ltilak13/ubiq/pull/866)
- [Pull request #846](https://github.com/Ltilak13/ubiq/pull/846)
- [Pull request #845](https://github.com/Ltilak13/ubiq/pull/845)
- [Pull request #839](https://github.com/Ltilak13/ubiq/pull/839)
- [Pull request #867](https://github.com/Ltilak13/ubiq/pull/867)
- [Pull request #844](https://github.com/Ltilak13/ubiq/pull/844)
- [Pull request #870](https://github.com/Ltilak13/ubiq/pull/870)
- [Pull request #868](https://github.com/Ltilak13/ubiq/pull/868)
- [Pull request #863](https://github.com/Ltilak13/ubiq/pull/863)
- [Pull request #864](https://github.com/Ltilak13/ubiq/pull/864)
- [Pull request #865](https://github.com/Ltilak13/ubiq/pull/865)
- [Pull request #862](https://github.com/Ltilak13/ubiq/pull/862)
- [Pull request #869](https://github.com/Ltilak13/ubiq/pull/869)
- [Pull request #842](https://github.com/Ltilak13/ubiq/pull/842)
- [Pull request #843](https://github.com/Ltilak13/ubiq/pull/843)
<!-- /ubiq:map -->

## Planned branches

Each branch name starts with `claude/jolly-bell-2izsxv` (shown as `…`).

| Step | Branch | Base |
| --- | --- | --- |
| `decision-0031` | `…-decision-0031` | `…-plan` |
| `catalog-from-glob` | `…-catalog-from-glob` | `…-decision-0031` |
| `coverage-exclusions-by-glob` | `…-coverage-exclusions-by-glob` | `…-catalog-from-glob` |
| `derive-install-list` | `…-derive-install-list` | `…-coverage-exclusions-by-glob` |
| `skill-overlay-optional` | `…-skill-overlay-optional` | `…-derive-install-list` |
| `skill-add-budget` | `…-skill-add-budget` | `…-skill-overlay-optional` |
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

### `decision-0031`

Proposes decision 0031. The owner's merge accepts it.

### `catalog-from-glob`

A catalog names its items by a glob, keeps hand-written entries for exceptions, and reports a glob that matches nothing. This repository's skills catalog becomes one glob. A schema change: follow the schema workflow.

Planned checks:

- `tests/test_catalogs.py::test_catalog_items_derive_from_a_glob`
- `tests/test_catalogs.py::test_a_new_file_under_the_glob_needs_no_catalog_edit`
- `tests/test_catalogs.py::test_a_glob_that_matches_no_file_is_an_error`

### `coverage-exclusions-by-glob`

A coverage exclusion names a glob with one reason. The per-skill entries in goal-governance.yaml become one glob, and a hand-written entry that the glob repeats is reported.

Planned checks:

- `tests/test_coverage.py::test_exclusion_globs_cover_new_files`
- `tests/test_coverage.py::test_an_exclusion_entry_that_repeats_a_glob_is_reported`

### `derive-install-list`

The install test reads the bundled skills from the skills glob, not from a typed list, and compares the glob with what the package ships.

Planned checks:

- `tests/test_skill_install.py::test_bundled_skills_follow_the_skill_glob`

### `skill-overlay-optional`

A skill with no overlay still appears in the README skill list and the routes that its frontmatter declares. Changes what `readme:` and `routes:` mean, so the owner reviews the skill text and the field before it merges.

Planned checks:

- `tests/test_overlays.py::test_a_skill_without_an_overlay_is_listed_in_the_readme`

### `skill-add-budget`

A repository-level test copies the tree, adds one skill, and counts the files changed to reach `ubiq check` green. It fails over 2.

Planned checks:

- `tests/test_adoption_budget.py::test_adding_a_skill_touches_at_most_two_files`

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

- `skill-overlay-optional` changes what `readme:` and `routes:` mean. The owner reviews it.
- AC3, upload to PyPI. Only the owner can reserve the `ubiq` name on PyPI and set up trusted
  publishing for the release workflow. `pypi-publish-job` prepares the workflow and stops
  there. Switching the install docs and `scripts/check_release_docs.py` to `pip install ubiq==X`
  needs a first published release, so no step exists for it yet. AC3 stays unmet until then.
