---
name: quick-adoption-goal
status: active
summary: 'The cost of starting and of each later record: derived registrations, fast paths, light installs'
criteria:
  AC1:
    assessment: unassessed
    priority: P2
    support: []
    gap: "Adding a skill to this repository touches about nine files, and 43 of the 72 overlays in an adopting agent-configuration repository only restate a file's name and namespace. Glossary rules cannot take a term from a file name, and catalogs, coverage exclusions, and the install test list are kept by hand."
  AC2:
    assessment: unassessed
    priority: P2
    support: []
    gap: "apply-ubiq starts with domain review, contexts, and schemas before the first passing check, and maintain-ubiq runs its full upgrade procedure for every version change."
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
  AC4:
    assessment: unassessed
    priority: P3
    support: []
    gap: "The README opens with a broad claim and reaches a first finding only after its setup steps. No demo shows a finding on a fresh repository."
  AC5:
    assessment: unassessed
    priority: P2
    support: []
    gap: "No end-to-end check counts the commands to the first passing check or the files touched to add a skill, so ceremony can grow without a failing check."
---

# Goal: adoption in minutes

This goal defines outcomes and acceptance evidence. It does not claim that Ubiq
supports these outcomes today. [Safe adoption and evolution](safe-adoption-evolution-goal.md)
owns migration and recovery; this goal owns the cost of starting and of each
later change. The [init-apply](../plans/init-apply.md) plan (issue #306) sequences the `init` and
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
