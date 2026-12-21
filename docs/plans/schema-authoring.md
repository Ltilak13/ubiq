---
name: schema-authoring
status: proposed
issue: 89
priority: P3
steps:
  schema-contract:
    decides: schema-contract
    requires: []
    status: done
    review:
      by: Ltilak13
      note: Decision 0018 is accepted as proposed in pull request 486.
      at: 525b6c6fcc10248002d7a93f5645bf6b54dfb012
      date: 2026-12-11
      untestable: Accepting a decision is a judgment; no executable test can decide it.
  yaml-schemas:
    requires: [schema-contract]
    pr: 521
    checks:
      - tests/test_new.py:
          - test_this_repository_stubs_a_decision_from_its_yaml_schema
          - test_a_yaml_schema_gives_the_same_stub_as_its_json_form
      - tests/test_schema_diagram.py:
          - test_yaml_schema_files_give_the_same_diagram_and_table_as_json
    advances:
      - goal: domain-schema-goal
        criterion: AC4
  linkml-trial:
    decides: linkml-source
    requires: [schema-contract]
    status: done
    review:
      by: Ltilak13
      note: Decision 0019 is accepted as proposed, keeping LinkML out of ubiq's own schemas.
      at: b5d8e1a36ece05a8764216c63145639c92527baf
      date: 2026-12-12
      untestable: Accepting a decision is a judgment; no executable test can decide it.
    advances:
      - goal: domain-schema-goal
        criterion: AC2
---

# Make ubiq's schemas easier to write

The [schema languages research](../research/schema-languages.md) keeps JSON Schema
as the contract and finds that the cost is in writing and reading the schemas.
This plan acts on [decision 0018](../decisions/0018-schema-contract.md). No other
plan carries work for the [domain model goal](../goals/domain-schema-goal.md).

The plan is `proposed`, so the sync mirrors nothing. Its `issue` is #89, the AC2
criterion issue of the domain model goal, until the plan has its own issue. A step
gets `checks:` in the pull request that starts its work, which cites the tests that
prove it. See [plan behavior](../github-sync.md#plan-behavior) for how each step syncs.

- `schema-contract`: Accept decision 0018, or replace it. The research is the
  evidence. The other steps start after it.
- `yaml-schemas`: Rewrite each schema in `.ubiq/schemas/` as YAML, with the same
  content. Update the `schemas:` bindings in [ubiq.yaml](../../ubiq.yaml), the
  cross-file `$ref` names such as `tracking.json#/properties/status`, and the docs
  that name a `.json` schema file. The test is that `ubiq check` reports the same
  findings on the repository before and after, and that `ubiq schema-diagram` and
  `ubiq new` read YAML schemas. `ubiq new` is in pull request #466, so this step
  starts after that pull request lands.
- `linkml-trial`: Write the plan record schema in LinkML, generate JSON Schema from
  it, and compare the result with `plan.yaml`. Answer the trial questions in the
  [research](../research/schema-languages.md#why-linkml-is-worth-a-trial). The
  result is a decision that adopts or rejects LinkML as a source. No binding changes
  in this step. The trial ran, and [decision 0019](../decisions/0019-linkml-source.md)
  rejects LinkML as the source of ubiq's own schemas.

## Step map

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. The links below the
diagram open the tracked steps and prerequisite plans. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=e213c5ba812a -->
```mermaid
flowchart LR
  accTitle: Which schema-authoring steps wait on which?
  accDescr {
    schema-authoring has 3 steps.
    No prerequisites: schema-contract.
    linkml-trial waits on schema-contract.
    yaml-schemas waits on schema-contract.
    Nothing waits on linkml-trial and yaml-schemas.
    Implemented by pull requests: yaml-schemas (#521).
  }
  step_1["linkml-trial"]
  step_2["schema-contract"]
  step_3["yaml-schemas"]
  pr_521["Pull request #35;521"]
  step_2 --> step_1
  step_2 --> step_3
  step_3 -->|implemented by| pr_521
  click pr_521 "https://github.com/Ltilak13/ubiq/pull/521"
```

**Open the records**

- [Pull request #521](https://github.com/Ltilak13/ubiq/pull/521)
<!-- /ubiq:map -->

</details>
