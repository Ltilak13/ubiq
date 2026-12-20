Feature: Frontmatter tracking
  Scenarios that prove the steps of the frontmatter tracking plan
  (frontmatter-tracking.md). A scenario tagged @<step> proves that step: the
  sync closes the step's issue when every scenario tagged with it passes.
  Steps: tests/scenarios/test_plan_scenarios.py.

  Background:
    Given a repository that mirrors its records to GitHub with this ubiq.yaml:
      """
      sync:
        repo: o/r
        label_prefix: "priority: "
        records:
          - {glob: "goals/*-goal.md", kind: goal}
          - {glob: "plans/*.md", kind: plan}
          - {glob: "features/*.md", kind: feature}
      """

  @feature-records
  Scenario: Feature records list in adoption order after the features they require
    Given the file "features/glossary.md":
      """
      ---
      name: glossary
      summary: Records that define terms.
      requires: []
      docs: docs/spec.md
      ---
      """
    And the file "features/links.md":
      """
      ---
      name: links
      summary: Links between records.
      requires: [glossary]
      docs: docs/spec.md
      ---
      """
    And the file "features/graphs.md":
      """
      ---
      name: graphs
      summary: Graphs of the links.
      requires: [links]
      docs: docs/spec.md
      ---
      """
    And the file "features/catalogs.md":
      """
      ---
      name: catalogs
      summary: Catalogs of records.
      requires: [glossary]
      docs: docs/spec.md
      ---
      """
    When I list the features in "features" in adoption order
    Then the adoption order is:
      | glossary |
      | catalogs |
      | links    |
      | graphs   |

  @feature-records
  Scenario: Features that require each other cannot be ordered
    Given the file "features/links.md":
      """
      ---
      name: links
      summary: Links between records.
      requires: [graphs]
      docs: docs/spec.md
      ---
      """
    And the file "features/graphs.md":
      """
      ---
      name: graphs
      summary: Graphs of the links.
      requires: [links]
      docs: docs/spec.md
      ---
      """
    When I list the features in "features" in adoption order
    Then the order fails with "requires cycle: graphs -> links -> graphs"

  @goal-issue-hardening
  Scenario: Only the sync's own markers count, wrapped criteria keep their whole title, and a listed number that is not an issue warns
    Given the file "goals/demo-goal.md":
      """
      ---
      name: demo-goal
      status: active
      criteria:
        AC1:
          assessment: unassessed
          support: []
          gap: Not started.
        AC2:
          assessment: unassessed
          support: []
          gap: Not started.
          issues: [7]
      ---

      1. AC1: The first criterion
         wraps onto a second line.
      2. AC2: The second criterion.
      """
    And GitHub has these issues:
      | issue | author  | marker                    |
      | 3     | someone | ubiq-goal: demo-goal AC1  |
    When I preview the sync
    Then the preview plans:
      | action | criterion | issue | title                                                      |
      | create | AC1       |       | demo-goal AC1: The first criterion wraps onto a second line. |
      | warn   | AC2       | 7     |                                                            |

  @sync-github
  Scenario: The preview plans what differs between the records and the issues and writes nothing
    Given the file "goals/demo-goal.md":
      """
      ---
      name: demo-goal
      status: active
      criteria:
        AC1:
          assessment: unassessed
          support: []
          gap: Not started.
          issues: [5]
        AC2:
          assessment: met
          support:
            - feature: demo
              implementation: {path: src/demo.py, anchor: "def demo("}
              check: {path: tests/test_demo.py, anchor: "def test_demo("}
          gap: None.
          review: {by: Reviewer, note: The test asserts the criterion.}
          issues: [6]
        AC3:
          assessment: unassessed
          support: []
          gap: Not started.
      ---

      1. AC1: The first criterion.
      2. AC2: The second criterion.
      3. AC3: The third criterion.
      """
    And GitHub has these issues:
      | issue | marker                   |
      | 5     | ubiq-goal: demo-goal AC1 |
      | 6     | ubiq-goal: demo-goal AC2 |
    When I preview the sync
    Then the preview plans:
      | action | criterion | issue |
      | noop   | AC1       |       |
      | close  | AC2       | 6     |
      | create | AC3       |       |

  @tracking-fields
  Scenario: A step's priority is the one priority label on its open issue
    Given the file "plans/demo.md":
      """
      ---
      name: demo
      status: active
      issue: 10
      trunk: main
      steps:
        first:
          issue: 11
          priority: P1
          requires: []
      ---
      """
    And GitHub has these issues:
      | issue | labels             |
      | 10    |                    |
      | 11    | priority: P3, bug  |
    And issue 10 has the sub-issues 11
    When I preview the sync
    Then the labels of issue 11 change by adding "priority: P1" and removing "priority: P3"

  @priority-inheritance
  Scenario: A step without its own priority takes the plan's
    Given the file "plans/demo.md":
      """
      ---
      name: demo
      status: active
      issue: 10
      priority: P2
      trunk: main
      steps:
        inherits:
          issue: 11
          requires: []
        overrides:
          issue: 12
          priority: P1
          requires: []
      ---
      """
    And GitHub has these issues:
      | issue |
      | 10    |
      | 11    |
      | 12    |
    And issue 10 has the sub-issues 11, 12
    When I preview the sync
    Then the labels of issue 11 change by adding "priority: P2"
    And the labels of issue 12 change by adding "priority: P1"

  @requires-links
  Scenario: A step's requires are the blocked-by links of its issue
    Given the file "plans/demo.md":
      """
      ---
      name: demo
      status: active
      issue: 10
      trunk: main
      steps:
        first:
          issue: 11
          requires: []
        second:
          issue: 12
          requires: [first]
        third:
          issue: 13
          requires: []
      ---
      """
    And GitHub has these issues:
      | issue |
      | 10    |
      | 11    |
      | 12    |
      | 13    |
    And issue 10 has the sub-issues 11, 12, 13
    And issue 13 is blocked by issue 11
    When I preview the sync
    Then issue 12 gets a blocked-by link to issue 11
    And issue 13 loses its blocked-by link to issue 11

  @part-of-sub-issues
  Scenario: Each step's issue is a sub-issue of the plan's issue and no other issue is
    Given the file "plans/demo.md":
      """
      ---
      name: demo
      status: active
      issue: 10
      trunk: main
      steps:
        first:
          issue: 11
          requires: []
        second:
          issue: 12
          requires: []
      ---
      """
    And GitHub has these issues:
      | issue |
      | 10    |
      | 11    |
      | 12    |
      | 99    |
    And issue 10 has the sub-issues 11, 99
    When I preview the sync
    Then issue 12 becomes a sub-issue of issue 10
    And issue 99 stops being a sub-issue of issue 10

  @feature-lifecycle
  Scenario: A planned feature gets an open issue and a shipped feature closes its issue
    Given the file "features/drafting.md":
      """
      ---
      name: drafting
      summary: Draft records.
      status: planned
      requires: []
      docs: docs/spec.md
      ---
      """
    And the file "features/shipping.md":
      """
      ---
      name: shipping
      summary: Ship records.
      status: shipped
      issue: 21
      requires: []
      docs: docs/spec.md
      ---
      """
    And GitHub has these issues:
      | issue |
      | 21    |
    When I preview the sync
    Then the preview plans:
      | action | feature  | issue |
      | create | drafting |       |
      | close  | shipping | 21    |

  @plan-records
  Scenario: A step without an issue gets one, marked with its plan and step
    Given the file "plans/demo.md":
      """
      ---
      name: demo
      status: active
      issue: 10
      trunk: main
      steps:
        tracked:
          issue: 11
          requires: []
        untracked:
          requires: [tracked]
      ---
      """
    And GitHub has these issues:
      | issue |
      | 10    |
      | 11    |
    And issue 10 has the sub-issues 11
    When I preview the sync
    Then the preview plans:
      | action | plan | step      | issue |
      | noop   | demo | tracked   |       |
      | create | demo | untracked |       |
    And the new issue for step "untracked" says:
      """
      <!-- ubiq-plan: demo untracked -->
      """

  @plan-records
  Scenario: A proposed plan mirrors none of its steps
    Given the file "plans/demo.md":
      """
      ---
      name: demo
      status: proposed
      issue: 10
      trunk: main
      steps:
        untracked:
          requires: []
      ---
      """
    And GitHub has these issues:
      | issue |
      | 10    |
    When I preview the sync
    Then the preview plans no "create" action

  @detect-plan-step-cycles
  Scenario: Steps that require each other in a cycle fail the check
    Given the plan schemas of this repository
    And the file "ubiq.yaml":
      """
      glossary:
        - {glob: "plans/*.md", term_field: name, ns: plan}
      docs: ["plans/*.md"]
      schemas:
        - schema: .ubiq/schemas/plan.yaml
          files: ["plans/*.md"]
          format: frontmatter
      """
    And the file "plans/demo.md":
      """
      ---
      name: demo
      status: active
      issue: 10
      trunk: main
      steps:
        first:
          requires: [second]
        second:
          requires: [first]
      ---
      """
    When I run "ubiq check --json"
    Then it fails with:
      | code | file          |
      | E014 | plans/demo.md |

  @pr-stacks
  Scenario: A stacked pull request must target the branch of its required record's pull request, and an open one puts its issue in review
    Given the file "ubiq.yaml":
      """
      schemas:
        - schema: record.json
          files: ["features/*.md"]
          format: frontmatter
      sync:
        repo: o/r
        records:
          - {glob: "features/*.md", kind: feature}
      """
    And the file "record.json":
      """
      {"type": "object"}
      """
    And the file "features/base.md":
      """
      ---
      name: base
      summary: The record the stack starts from.
      status: planned
      issue: 11
      requires: []
      docs: docs/spec.md
      pr: 31
      ---
      """
    And the file "features/top.md":
      """
      ---
      name: top
      summary: The record stacked on base.
      status: planned
      issue: 12
      requires: [base]
      docs: docs/spec.md
      pr: 32
      ---
      """
    And GitHub has these issues:
      | issue |
      | 11    |
      | 12    |
    And pull request 31 from "work/base" into "main" is open
    And pull request 32 from "work/top" into "main" is open
    When I preview the sync
    Then the preview plans:
      | action | record | pr | base |
      | stack  | top    | 32 | main |
    And the labels of issue 12 change by adding "status: in review"

  @schema-edge-diagrams
  Scenario: A marked block selects only the requires relationship
    Given a tracking record with two requirements and a separate parent
    When I publish the requires graph in a marked block
    Then the block contains exactly the two dependency arrows
    And the checker accepts the published block

  @schema-edge-diagrams
  Scenario: A new requirement makes the published block stale
    Given a tracking record with two requirements and a separate parent
    When I publish the requires graph in a marked block
    Then the checker accepts the published block
    When the record adds its parent as a third requirement
    And I run "ubiq check --json"
    Then it warns with "ubiq graph --kind requires --format mermaid" in:
      | code | file      |
      | W009 | g/work.md |

  @schema-edge-diagrams
  Scenario: Regenerating the block preserves each priority class
    Given a tracking record with two requirements and a separate parent
    When I publish the requires graph in a marked block
    Then a second generation gives identical output
    And the dependency nodes have their declared priority classes

  @schema-edge-diagrams
  Scenario: The pilot plan publishes a current typed graph
    Given the frontmatter tracking pilot repository
    When I run "ubiq check --json"
    Then the pilot plan contains a current requires block

  @mermaid-blocks
  Scenario: A marked Mermaid block that differs from the records' graph warns with the command that regenerates it
    Given the file "ubiq.yaml":
      """
      glossary:
        - {glob: "skills/*/SKILL.md", term_field: name, ns: skill}
      docs: ["skills/**/*.md"]
      ref_fields: [uses]
      edges:
        invoke: {blocked_by: disable-model-invocation}
      """
    And the file "skills/ship/SKILL.md":
      """
      ---
      name: ship
      uses: [push]
      ---

      Ship it.
      """
    And the file "skills/push/SKILL.md":
      """
      ---
      name: push
      ---

      Push it.
      """
    And the file "skills/ship/notes.md":
      """
      <!-- ubiq:graph target=ship -->
      ```mermaid
      flowchart LR
        ship --> deploy
      ```
      <!-- /ubiq:graph -->
      """
    When I run "ubiq graph ship --format mermaid"
    Then it prints these lines in order:
      | flowchart LR   |
      | ship --> push  |
    When I run "ubiq check --json"
    Then it warns with "ubiq graph ship --format mermaid" in:
      | code | file                 |
      | W009 | skills/ship/notes.md |

  @workflow-records-rest
  Scenario: A workflow without a catalog entry fails naming it
    Given a repository that catalogs its GitHub workflows
    And the file ".github/workflows/extra.yml":
      """
      on: push
      jobs:
        test:
          runs-on: ubuntu-latest
          steps:
            - run: echo extra
      """
    When I run "ubiq check --json"
    Then it fails with:
      | code | file                          |
      | E007 | .ubiq/catalogs/workflows.json |
    And a diagnostic names ".github/workflows/extra.yml"

  @workflow-records-rest
  Scenario: A catalog entry naming a missing feature fails at its line
    Given a repository that catalogs its GitHub workflows
    And the file ".ubiq/catalogs/workflows.json":
      """
      {
        "workflows": [
          {
            "file": ".github/workflows/ci.yml",
            "purpose": "Run the checks.",
            "implements": ["no-such-feature"]
          }
        ]
      }
      """
    When I run "ubiq check --json"
    Then it fails with:
      | code | file                          |
      | E006 | .ubiq/catalogs/workflows.json |
    And "E006" is reported at line 6 of ".ubiq/catalogs/workflows.json"

  @workflow-records-rest
  Scenario: A catalog entry reading a missing record fails at its line
    Given a repository that catalogs its GitHub workflows
    And the file ".ubiq/catalogs/workflows.json":
      """
      {
        "workflows": [
          {
            "file": ".github/workflows/ci.yml",
            "purpose": "Run the checks.",
            "reads": {"plan": ["roadmap"], "decision": ["no-such-decision"]}
          }
        ]
      }
      """
    When I run "ubiq check --json"
    Then it fails with:
      | code | file                          |
      | E006 | .ubiq/catalogs/workflows.json |
    And "E006" is reported at line 6 of ".ubiq/catalogs/workflows.json"
    And a diagnostic names "no-such-decision"

  @workflow-records-rest
  Scenario: A workflow that breaks the pinned schema fails
    Given a repository that catalogs its GitHub workflows
    And the file ".github/workflows/ci.yml":
      """
      on: push
      jobs:
        test:
          runs-onn: ubuntu-latest
          steps:
            - run: echo ci
      """
    When I run "ubiq check --json"
    Then it fails with:
      | code | file                     |
      | E009 | .github/workflows/ci.yml |

  @workflow-records-rest
  Scenario: Every workflow, the action, and the hooks of this repository are typed and valid
    Given the frontmatter tracking pilot repository
    When I run "ubiq coverage --json"
    Then each GitHub workflow, "action.yml", and ".pre-commit-hooks.yaml" is typed and valid

  @workflow-records-rest
  Scenario: The published diagram of features, workflows, and records is checked
    Given a repository that catalogs its GitHub workflows
    When I publish the workflow diagram in "docs/guide.md"
    Then the checker accepts the published workflow diagram
    When the catalog entry implements "other" instead of "sync"
    And I run "ubiq check --json"
    Then it warns with "ubiq diagram workflows" in:
      | code | file          |
      | W009 | docs/guide.md |

  @backfill
  Scenario: An open issue that no record names is listed as unbacked
    Given the file "plans/demo.md":
      """
      ---
      name: demo
      status: active
      issue: 10
      trunk: main
      steps:
        first:
          issue: 11
          requires: []
      ---
      """
    And GitHub has these issues:
      | issue | author  | state  |
      | 10    |         |        |
      | 11    |         |        |
      | 50    | someone |        |
      | 51    | someone | closed |
    And issue 10 has the sub-issues 11
    When I preview the sync
    Then the preview plans:
      | action   | issue |
      | unbacked | 50    |
    And the preview plans no "unbacked" action for issue 51

  @step-proof
  Rule: Passing cases prove a feature and a later failure reports a regression

    Background:
      Given the file "features/demo.md":
        """
        ---
        name: demo
        summary: Demo feature
        status: planned
        scenario: true
        issue: 5
        ---
        """
      And the file "features/demo.feature":
        """
        Feature: Demo
          @demo
          Scenario: First acceptance case
            Given a prerequisite
          @demo
          Scenario: Second acceptance case
            Given another prerequisite
        """

    Scenario: A feature ships when all its cases pass
      Given GitHub has these issues:
        | issue |
        | 5     |
      When I preview the sync with these scenario results:
        | feature               | line | outcome |
        | features/demo.feature | 3    | passed  |
        | features/demo.feature | 6    | passed  |
      Then the preview plans:
        | action | issue |
        | close  | 5     |
      And the feature close comment names the commit and tagged scenarios

    Scenario: One failed case keeps the feature issue open
      Given GitHub has these issues:
        | issue |
        | 5     |
      When I preview the sync with these scenario results:
        | feature               | line | outcome |
        | features/demo.feature | 3    | passed  |
        | features/demo.feature | 6    | failed  |
      Then the preview plans no "close" action for issue 5

    Scenario: A later failure opens a regression issue
      Given GitHub has these issues:
        | issue | state  |
        | 5     | closed |
      When I preview the sync with these scenario results:
        | feature               | line | outcome |
        | features/demo.feature | 3    | passed  |
        | features/demo.feature | 6    | failed  |
      Then the regression issue refers to the feature and its tagged scenarios

  @step-proof
  Rule: A scenario binding or a review supports completion

    Scenario: A scenario-bound record needs a matching scenario
      Given the file "features/demo.md":
        """
        ---
        name: demo
        summary: Demo feature
        status: planned
        scenario: true
        ---
        """
      When I run "ubiq check --json"
      Then it fails with:
        | code | file             |
        | E016 | features/demo.md |

    Scenario: A plan step closes independently when its cases pass
      Given the file "plans/rollout.md":
        """
        ---
        name: rollout
        status: active
        trunk: main
        issue: 4
        steps:
          first: {issue: 6, scenario: true, requires: []}
          second: {issue: 7, requires: []}
        ---
        """
      And the file "plans/rollout.feature":
        """
        Feature: Rollout
          @first
          Scenario: The first step works
            Given a prerequisite
        """
      And GitHub has these issues:
        | issue |
        | 4     |
        | 6     |
        | 7     |
      When I preview the sync with these scenario results:
        | feature               | line | outcome |
        | plans/rollout.feature | 3    | passed  |
      Then the preview plans:
        | action | issue |
        | close  | 6     |
      And the preview plans no "close" action for issue 7

    Scenario: A hand-shipped feature needs a review
      Given the file "features/demo.md":
        """
        ---
        name: demo
        summary: Demo feature
        status: shipped
        ---
        """
      When I run "ubiq check --json"
      Then it warns with "cite tests (checks:), tag scenarios (scenario: true), or add a review" in:
        | code | file             |
        | W011 | features/demo.md |
