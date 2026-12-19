---
name: quick-adoption-goal
status: active
summary: 'The cost of starting and of each later record: derived registrations, fast paths, light installs'
criteria:
  AC1:
    checks:
      - tests/test_term_from_stem.py:
          - test_stem_names_a_record_without_a_name_field
      - tests/test_catalogs.py:
          - test_catalog_items_derive_from_a_glob
          - test_a_new_file_under_the_glob_needs_no_catalog_edit
      - tests/test_skill_install.py:
          - test_bundled_skills_follow_the_skill_glob
      - tests/test_coverage.py:
          - test_exclusion_globs_cover_new_files
      - tests/test_overlays.py:
          - test_a_skill_without_an_overlay_is_listed_in_the_readme
      - tests/test_adoption_budget.py:
          - test_adding_a_skill_touches_at_most_two_files
    priority: P2
    support:
      - feature: glossary
        implementation: {path: src/ubiq/glossary.py, anchor: rule.term_from}
        check: {path: tests/test_term_from_stem.py, anchor: def test_stem_names_a_record_without_a_name_field}
      - feature: catalogs
        implementation: {path: src/ubiq/catalog.py, anchor: def glob_matches}
        check: {path: tests/test_catalogs.py, anchor: def test_catalog_items_derive_from_a_glob}
      - feature: catalogs
        implementation: {path: src/ubiq/catalog.py, anchor: def glob_matches}
        check: {path: tests/test_catalogs.py, anchor: def test_a_new_file_under_the_glob_needs_no_catalog_edit}
      - feature: catalogs
        implementation: {path: src/ubiq/catalog.py, anchor: def glob_matches}
        check: {path: tests/test_skill_install.py, anchor: def test_bundled_skills_follow_the_skill_glob}
      - feature: typed-coverage
        implementation: {path: src/ubiq/coverage.py, anchor: "Selected files minus ignores, then exclusions"}
        check: {path: tests/test_coverage.py, anchor: def test_exclusion_globs_cover_new_files}
      - feature: overlays
        implementation: {path: src/ubiq/readmes.py, anchor: def declarations(}
        check: {path: tests/test_overlays.py, anchor: def test_a_skill_without_an_overlay_is_listed_in_the_readme}
      - feature: adoption-scorecard
        implementation: {path: tests/fixtures/adoption-budget.json, anchor: files_per_added_skill}
        check: {path: tests/test_adoption_budget.py, anchor: def test_adding_a_skill_touches_at_most_two_files}
  AC2:
    assessment: partial
    priority: P2
    support:
      - feature: adoption-scorecard
        implementation: {path: skills/apply-ubiq/SKILL.md, anchor: "## 3. Reach green, then add CI"}
        check: {path: tests/test_skill_procedures.py, anchor: def test_apply_ubiq_adds_ci_before_domain_review}
      - feature: adoption-scorecard
        implementation: {path: skills/apply-ubiq/SKILL.md, anchor: ubiq compare --since}
        check: {path: tests/test_skill_procedures.py, anchor: def test_apply_ubiq_names_ubiq_compare_in_ci}
      - feature: adoption-scorecard
        implementation: {path: skills/maintain-ubiq/SKILL.md, anchor: "### 0.0 Choose the path"}
        check: {path: tests/test_skill_procedures.py, anchor: def test_maintain_ubiq_has_a_patch_and_minor_path}
      - feature: adoption-scorecard
        implementation: {path: skills/maintain-ubiq/SKILL.md, anchor: "**Full procedure (major):**"}
        check: {path: tests/test_skill_procedures.py, anchor: def test_maintain_ubiq_keeps_the_full_procedure_for_major}
    gap: "The tests read the skill text: apply-ubiq puts a passing check and CI with ubiq compare ahead of domain review, and maintain-ubiq has a short patch and minor path beside the full major procedure. No test runs apply-ubiq on a fresh repository to show that it reaches a passing check. The assessment stays partial until the owner records a review against the acceptance text, which an agent does not sign."
    untestable: "apply-ubiq and maintain-ubiq are procedures that an agent follows. A test reads their text, but CI cannot run an agent through them, and whether the patch and minor path is short is a judgment."
  AC3:
    assessment: partial
    priority: P2
    support:
      - feature: adoption-scorecard
        implementation: {path: src/ubiq/scenarios.py, anchor: GHERKIN_EXTRA}
        check: {path: tests/test_packaging.py, anchor: def test_scenario_commands_name_the_gherkin_extra_when_missing}
      - feature: adoption-scorecard
        implementation: {path: pyproject.toml, anchor: "gherkin-official>="}
        check: {path: tests/test_packaging.py, anchor: def test_core_install_has_no_gherkin_dependency}
      - feature: adoption-scorecard
        implementation: {path: .github/workflows/release-version.yml, anchor: "pypa/gh-action-pypi-publish"}
        check: {path: tests/test_release_workflow.py, anchor: def test_publish_job_uses_trusted_publishing_and_no_token}
    gap: "The core install no longer needs the Gherkin parser, which is the extra `ubiq[gherkin]`, and the release workflow has an inert trusted-publishing job. No release is on PyPI, and `pip install ubiq` returns 404 today. The owner must reserve the `ubiq` name on PyPI and set up trusted publishing; until the first release is published this criterion is not met, and no agent can mark it met."
    untestable: "The criterion waits on the first release to PyPI, which the owner publishes outside the repository."
  AC4:
    assessment: partial
    priority: P3
    support:
      - feature: adoption-scorecard
        implementation: {path: README.md, anchor: "Ubiq checks the definitions, record fields, and links that a repository's prose depends on"}
        check: {path: tests/test_readme.py, anchor: def test_readme_opens_with_a_single_sentence_statement}
      - feature: adoption-scorecard
        implementation: {path: scripts/demo_first_finding.sh, anchor: LIMIT=60}
        check: {path: tests/test_first_finding_demo.py, anchor: def test_a_fresh_repository_reaches_a_finding}
      - feature: adoption-scorecard
        implementation: {path: scripts/demo_first_finding.sh, anchor: first finding took}
        check: {path: tests/test_first_finding_demo.py, anchor: def test_the_demo_fails_when_no_finding_prints}
      - feature: adoption-scorecard
        implementation: {path: .github/workflows/ci.yml, anchor: first-finding-demo}
        check: {path: tests/test_adoption_workflow.py, anchor: def test_ci_runs_the_first_finding_demo}
    gap: "The README test checks that the opening is one sentence, not that the sentence says what ubiq does. CI runs the demo and fails when it takes over 60 seconds. The assessment stays partial until the owner records a review against the acceptance text, which an agent does not sign."
    untestable: "Whether the README's first sentence says what ubiq does is a judgment. The tests check only that it is one sentence and that the demo reaches a finding in time."
  AC5:
    checks:
      - tests/test_adoption_budget.py:
          - test_first_passing_check_within_two_commands
          - test_elapsed_time_is_reported_and_not_gated
          - test_adding_a_skill_touches_at_most_two_files
    priority: P2
    support:
      - feature: adoption-scorecard
        implementation: {path: tests/fixtures/adoption-budget.json, anchor: first_passing_check_commands}
        check: {path: tests/test_adoption_budget.py, anchor: def test_first_passing_check_within_two_commands}
      - feature: adoption-scorecard
        implementation: {path: tests/test_adoption_budget.py, anchor: def report(}
        check: {path: tests/test_adoption_budget.py, anchor: def test_elapsed_time_is_reported_and_not_gated}
      - feature: adoption-scorecard
        implementation: {path: tests/fixtures/adoption-budget.json, anchor: files_per_added_skill}
        check: {path: tests/test_adoption_budget.py, anchor: def test_adding_a_skill_touches_at_most_two_files}
---

# Goal: adoption in minutes

This goal defines outcomes and acceptance evidence. It does not claim that Ubiq
supports these outcomes today. [Safe adoption and evolution](safe-adoption-evolution-goal.md)
owns migration and recovery; this goal owns the cost of starting and of each
later change. The [init-apply](../plans/done/init-apply.md) plan (issue #306) sequences the `init` and
apply-ubiq work toward AC1, AC2, and AC5.

## Objective

A repository reaches its first useful finding in minutes, and each later record
costs one file. Ubiq derives what it can from paths and globs, and asks the author
to declare only what it cannot derive.

## Derive, declare only exceptions

A registration that restates a file's name, its namespace, or its membership in a
list is ceremony: Ubiq can read it from the path. Declarations stay for facts that a
path cannot carry, such as the kind of an edge or a blocked invocation.

## Measure the cost

End-to-end checks count two numbers: the commands to the first passing check on a fresh
fixture repository, and the files touched to add one skill. Each count has a budget, and
CI fails when a change exceeds it: two commands, and two files per added skill. The time to
the first passing check is reported and gates nothing, because wall time varies on shared
runners.

## Acceptance evidence

The goal is achieved when:

1. AC1: Adding a file of a registered kind needs no overlay or list edit. A glossary
   rule can take a term from the file name, and catalogs, coverage exclusions, and
   install lists derive from globs. Adding a skill to this repository touches at
   most two files.
2. AC2: apply-ubiq reaches a passing check, with `ubiq compare` in CI, before any
   domain modeling, and maintain-ubiq handles a patch or minor upgrade in a short
   path that keeps its full procedure for major upgrades.
3. AC3: The core linker installs from PyPI with only its parsing dependencies, and
   Gherkin scenario checks install as the `ubiq[gherkin]` extra. A command that needs the
   parser without it fails with a message that names the install command. The release
   workflow is ready to publish, but the upload waits on the owner, who reserves the
   `ubiq` name on PyPI and sets up trusted publishing; this criterion stays unmet until the
   first release is published.
4. AC4: The README states what Ubiq does in one sentence, and a demo on a fresh
   repository reaches a first finding in under a minute.
5. AC5: End-to-end checks count the commands to the first passing check and the files
   touched to add a skill, and CI fails when a count exceeds its budget of two commands
   or two files per added skill. The time to the first passing check is reported, not gated.

<details>
<summary>AC1 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC1 base=8cba4085b794 -->
```mermaid
flowchart TD
  accTitle: Does quick-adoption-goal meet AC1, and what supports it?
  accDescr {
    AC1 is checked by cited tests.
    Supported by glossary, which cites tests/test_term_from_stem.py test_stem_names_a_record_without_a_name_field.
    Supported by catalogs, which cites tests/test_catalogs.py test_catalog_items_derive_from_a_glob.
    Supported by catalogs, which cites tests/test_catalogs.py test_a_new_file_under_the_glob_needs_no_catalog_edit.
    Supported by catalogs, which cites tests/test_skill_install.py test_bundled_skills_follow_the_skill_glob.
    Supported by typed-coverage, which cites tests/test_coverage.py test_exclusion_globs_cover_new_files.
    Supported by overlays, which cites tests/test_overlays.py test_a_skill_without_an_overlay_is_listed_in_the_readme.
    Supported by adoption-scorecard, which cites tests/test_adoption_budget.py test_adding_a_skill_touches_at_most_two_files.
  }
  goal["quick-adoption-goal"]
  criterion["AC1 (checked by cited tests)"]
  feature_1["glossary"]
  check_1["tests/test_term_from_stem.py#35;def test_stem_names_a_record_without_a_name_field"]
  feature_2["catalogs"]
  check_2["tests/test_catalogs.py#35;def test_catalog_items_derive_from_a_glob"]
  check_3["tests/test_catalogs.py#35;def test_a_new_file_under_the_glob_needs_no_catalog_edit"]
  check_4["tests/test_skill_install.py#35;def test_bundled_skills_follow_the_skill_glob"]
  feature_3["typed-coverage"]
  check_5["tests/test_coverage.py#35;def test_exclusion_globs_cover_new_files"]
  feature_4["overlays"]
  check_6["tests/test_overlays.py#35;def test_a_skill_without_an_overlay_is_listed_in_the_readme"]
  feature_5["adoption-scorecard"]
  check_7["tests/test_adoption_budget.py#35;def test_adding_a_skill_touches_at_most_two_files"]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  criterion -->|supported by| feature_2
  feature_2 -->|cites| check_2
  feature_2 -->|cites| check_3
  feature_2 -->|cites| check_4
  criterion -->|supported by| feature_3
  feature_3 -->|cites| check_5
  criterion -->|supported by| feature_4
  feature_4 -->|cites| check_6
  criterion -->|supported by| feature_5
  feature_5 -->|cites| check_7
  click feature_1 "../../src/ubiq/features/glossary.md"
  click check_1 "../../tests/test_term_from_stem.py#L24"
  click feature_2 "../../src/ubiq/features/catalogs.md"
  click check_2 "../../tests/test_catalogs.py#L38"
  click check_3 "../../tests/test_catalogs.py#L46"
  click check_4 "../../tests/test_skill_install.py#L41"
  click feature_3 "../../src/ubiq/features/typed-coverage.md"
  click check_5 "../../tests/test_coverage.py#L601"
  click feature_4 "../../src/ubiq/features/overlays.md"
  click check_6 "../../tests/test_overlays.py#L30"
  click feature_5 "../../src/ubiq/features/adoption-scorecard.md"
  click check_7 "../../tests/test_adoption_budget.py#L54"
```

**Open the records**

- [glossary](../../src/ubiq/features/glossary.md)
- [tests/test_term_from_stem.py#def test_stem_names_a_record_without_a_name_field](../../tests/test_term_from_stem.py#L24)
- [catalogs](../../src/ubiq/features/catalogs.md)
- [tests/test_catalogs.py#def test_catalog_items_derive_from_a_glob](../../tests/test_catalogs.py#L38)
- [tests/test_catalogs.py#def test_a_new_file_under_the_glob_needs_no_catalog_edit](../../tests/test_catalogs.py#L46)
- [tests/test_skill_install.py#def test_bundled_skills_follow_the_skill_glob](../../tests/test_skill_install.py#L41)
- [typed-coverage](../../src/ubiq/features/typed-coverage.md)
- [tests/test_coverage.py#def test_exclusion_globs_cover_new_files](../../tests/test_coverage.py#L601)
- [overlays](../../src/ubiq/features/overlays.md)
- [tests/test_overlays.py#def test_a_skill_without_an_overlay_is_listed_in_the_readme](../../tests/test_overlays.py#L30)
- [adoption-scorecard](../../src/ubiq/features/adoption-scorecard.md)
- [tests/test_adoption_budget.py#def test_adding_a_skill_touches_at_most_two_files](../../tests/test_adoption_budget.py#L54)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC2 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC2 base=53c14759fd2a -->
```mermaid
flowchart TD
  accTitle: Does quick-adoption-goal meet AC2, and what supports it?
  accDescr {
    AC2 is partial.
    Supported by adoption-scorecard, which cites tests/test_skill_procedures.py test_apply_ubiq_adds_ci_before_domain_review.
    Supported by adoption-scorecard, which cites tests/test_skill_procedures.py test_apply_ubiq_names_ubiq_compare_in_ci.
    Supported by adoption-scorecard, which cites tests/test_skill_procedures.py test_maintain_ubiq_has_a_patch_and_minor_path.
    Supported by adoption-scorecard, which cites tests/test_skill_procedures.py test_maintain_ubiq_keeps_the_full_procedure_for_major.
  }
  goal["quick-adoption-goal"]
  criterion["AC2 (partial)"]
  feature_1["adoption-scorecard"]
  check_1["tests/test_skill_procedures.py#35;def test_apply_ubiq_adds_ci_before_domain_review"]
  check_2["tests/test_skill_procedures.py#35;def test_apply_ubiq_names_ubiq_compare_in_ci"]
  check_3["tests/test_skill_procedures.py#35;def test_maintain_ubiq_has_a_patch_and_minor_path"]
  check_4["tests/test_skill_procedures.py#35;def test_maintain_ubiq_keeps_the_full_procedure_for_major"]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  feature_1 -->|cites| check_3
  feature_1 -->|cites| check_4
  click feature_1 "../../src/ubiq/features/adoption-scorecard.md"
  click check_1 "../../tests/test_skill_procedures.py#L19"
  click check_2 "../../tests/test_skill_procedures.py#L29"
  click check_3 "../../tests/test_skill_procedures.py#L43"
  click check_4 "../../tests/test_skill_procedures.py#L53"
```

**Open the records**

- [adoption-scorecard](../../src/ubiq/features/adoption-scorecard.md)
- [tests/test_skill_procedures.py#def test_apply_ubiq_adds_ci_before_domain_review](../../tests/test_skill_procedures.py#L19)
- [tests/test_skill_procedures.py#def test_apply_ubiq_names_ubiq_compare_in_ci](../../tests/test_skill_procedures.py#L29)
- [tests/test_skill_procedures.py#def test_maintain_ubiq_has_a_patch_and_minor_path](../../tests/test_skill_procedures.py#L43)
- [tests/test_skill_procedures.py#def test_maintain_ubiq_keeps_the_full_procedure_for_major](../../tests/test_skill_procedures.py#L53)
<!-- /ubiq:map -->
</details>

<details>
<summary>AC3 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC3 base=8cdae7e20a2a -->
```mermaid
flowchart TD
  accTitle: Does quick-adoption-goal meet AC3, and what supports it?
  accDescr {
    AC3 is partial.
    Supported by adoption-scorecard, which cites tests/test_packaging.py test_scenario_commands_name_the_gherkin_extra_when_missing.
    Supported by adoption-scorecard, which cites tests/test_packaging.py test_core_install_has_no_gherkin_dependency.
    Supported by adoption-scorecard, which cites tests/test_release_workflow.py test_publish_job_uses_trusted_publishing_and_no_token.
  }
  goal["quick-adoption-goal"]
  criterion["AC3 (partial)"]
  feature_1["adoption-scorecard"]
  check_1["tests/test_packaging.py#35;def test_scenario_commands_name_the_gherkin_extra_when_missing"]
  check_2["tests/test_packaging.py#35;def test_core_install_has_no_gherkin_dependency"]
  check_3["tests/test_release_workflow.py#35;def test_publish_job_uses_trusted_publishing_and_no_token"]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  feature_1 -->|cites| check_3
  click feature_1 "../../src/ubiq/features/adoption-scorecard.md"
  click check_1 "../../tests/test_packaging.py#L44"
  click check_2 "../../tests/test_packaging.py#L69"
  click check_3 "../../tests/test_release_workflow.py#L30"
```

**Open the records**

- [adoption-scorecard](../../src/ubiq/features/adoption-scorecard.md)
- [tests/test_packaging.py#def test_scenario_commands_name_the_gherkin_extra_when_missing](../../tests/test_packaging.py#L44)
- [tests/test_packaging.py#def test_core_install_has_no_gherkin_dependency](../../tests/test_packaging.py#L69)
- [tests/test_release_workflow.py#def test_publish_job_uses_trusted_publishing_and_no_token](../../tests/test_release_workflow.py#L30)
<!-- /ubiq:map -->
</details>

<details>
<summary>AC4 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC4 base=e1905dea255b -->
```mermaid
flowchart TD
  accTitle: Does quick-adoption-goal meet AC4, and what supports it?
  accDescr {
    AC4 is partial.
    Supported by adoption-scorecard, which cites tests/test_readme.py test_readme_opens_with_a_single_sentence_statement.
    Supported by adoption-scorecard, which cites tests/test_first_finding_demo.py test_a_fresh_repository_reaches_a_finding.
    Supported by adoption-scorecard, which cites tests/test_first_finding_demo.py test_the_demo_fails_when_no_finding_prints.
    Supported by adoption-scorecard, which cites tests/test_adoption_workflow.py test_ci_runs_the_first_finding_demo.
  }
  goal["quick-adoption-goal"]
  criterion["AC4 (partial)"]
  feature_1["adoption-scorecard"]
  check_1["tests/test_readme.py#35;def test_readme_opens_with_a_single_sentence_statement"]
  check_2["tests/test_first_finding_demo.py#35;def test_a_fresh_repository_reaches_a_finding"]
  check_3["tests/test_first_finding_demo.py#35;def test_the_demo_fails_when_no_finding_prints"]
  check_4["tests/test_adoption_workflow.py#35;def test_ci_runs_the_first_finding_demo"]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  feature_1 -->|cites| check_3
  feature_1 -->|cites| check_4
  click feature_1 "../../src/ubiq/features/adoption-scorecard.md"
  click check_1 "../../tests/test_readme.py#L8"
  click check_2 "../../tests/test_first_finding_demo.py#L11"
  click check_3 "../../tests/test_first_finding_demo.py#L22"
  click check_4 "../../tests/test_adoption_workflow.py#L61"
```

**Open the records**

- [adoption-scorecard](../../src/ubiq/features/adoption-scorecard.md)
- [tests/test_readme.py#def test_readme_opens_with_a_single_sentence_statement](../../tests/test_readme.py#L8)
- [tests/test_first_finding_demo.py#def test_a_fresh_repository_reaches_a_finding](../../tests/test_first_finding_demo.py#L11)
- [tests/test_first_finding_demo.py#def test_the_demo_fails_when_no_finding_prints](../../tests/test_first_finding_demo.py#L22)
- [tests/test_adoption_workflow.py#def test_ci_runs_the_first_finding_demo](../../tests/test_adoption_workflow.py#L61)
<!-- /ubiq:map -->
</details>

<details>
<summary>AC5 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC5 base=a19076f67fca -->
```mermaid
flowchart TD
  accTitle: Does quick-adoption-goal meet AC5, and what supports it?
  accDescr {
    AC5 is checked by cited tests.
    Supported by adoption-scorecard, which cites tests/test_adoption_budget.py test_first_passing_check_within_two_commands.
    Supported by adoption-scorecard, which cites tests/test_adoption_budget.py test_elapsed_time_is_reported_and_not_gated.
    Supported by adoption-scorecard, which cites tests/test_adoption_budget.py test_adding_a_skill_touches_at_most_two_files.
  }
  goal["quick-adoption-goal"]
  criterion["AC5 (checked by cited tests)"]
  feature_1["adoption-scorecard"]
  check_1["tests/test_adoption_budget.py#35;def test_first_passing_check_within_two_commands"]
  check_2["tests/test_adoption_budget.py#35;def test_elapsed_time_is_reported_and_not_gated"]
  check_3["tests/test_adoption_budget.py#35;def test_adding_a_skill_touches_at_most_two_files"]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  feature_1 -->|cites| check_3
  click feature_1 "../../src/ubiq/features/adoption-scorecard.md"
  click check_1 "../../tests/test_adoption_budget.py#L116"
  click check_2 "../../tests/test_adoption_budget.py#L125"
  click check_3 "../../tests/test_adoption_budget.py#L54"
```

**Open the records**

- [adoption-scorecard](../../src/ubiq/features/adoption-scorecard.md)
- [tests/test_adoption_budget.py#def test_first_passing_check_within_two_commands](../../tests/test_adoption_budget.py#L116)
- [tests/test_adoption_budget.py#def test_elapsed_time_is_reported_and_not_gated](../../tests/test_adoption_budget.py#L125)
- [tests/test_adoption_budget.py#def test_adding_a_skill_touches_at_most_two_files](../../tests/test_adoption_budget.py#L54)
<!-- /ubiq:map -->
</details>
