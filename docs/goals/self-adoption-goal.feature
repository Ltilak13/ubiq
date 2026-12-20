Feature: Proven self-adoption

  @AC1
  Scenario: catalogs
    Then a configured catalog resolves actual inventory entries

  @AC2
  Scenario: change-review
    Then pull request comparisons run against the immutable event base

  @AC3
  Scenario: composition-edges
    Then configured composition edges connect actual skill records

  @AC4
  Scenario: criterion-scenarios
    Then goal criteria have tagged executable scenarios

  @AC5
  Scenario: cross-repository-composition
    Then no external composition is configured

  @AC6
  Scenario: decision-records
    Then decision records are registered and mirrored offline

  @AC7
  Scenario: feature-planning
    Then the plan command orders shipped features

  @AC8
  Scenario: field-links
    Then managed feature field links resolve to records

  @AC9
  Scenario: field-refs
    Then configured record fields resolve references

  @AC10
  Scenario: frontmatter-schemas
    Then schemas validate selected real records

  @AC11
  Scenario: github-sync
    Then the configured mirror produces desired records offline

  @AC12
  Scenario: glossary
    Then the configured glossary loads actual records

  @AC13
  Scenario: graph-blocks
    Then a graph block is checked in a scanned document

  @AC14
  Scenario: id-references
    Then configured identifiers resolve actual references

  @AC15
  Scenario: markdown-references
    Then markdown links resolve actual records

  @AC16
  Scenario: no-code-checks
    Then the release runs the published no-code recipe

  @AC17
  Scenario: overlap
    Then the overlap command reports actual record pairs

  @AC18
  Scenario: overlays
    Then configured overlays apply to actual records

  @AC19
  Scenario: plan-records
    Then plan records are registered and mirrored offline

  @AC20
  Scenario: query
    Then the goal query returns valid fresh results

  @AC21
  Scenario: record-graphs
    Then a record-graph query returns a resolved neighbor and declared edge

  @AC22
  Scenario: restated-values
    Then the summary field is checked for restatement

  @AC23
  Scenario: support-matrix
    Then the configured support matrix has actual records

  @AC24
  Scenario: symbol-records
    Then the configured symbol coverage resolves actual contracts

  @AC25
  Scenario: tracking-fields
    Then the mirror reads real tracking fields

  @AC26
  Scenario: typed-coverage
    Then typed coverage measures real selected files

  @AC27
  Scenario: adoption-scorecard
    Then the adoption scorecard measures this repository

  @AC28
  Scenario: mermaid-accessibility
    Then the graph output and the repository's Mermaid blocks carry accessible titles

  @AC29
  Scenario: step-pr-drift
    Then the sync checks this repository's plan step branches for unlisted pull requests

  @AC30
  Scenario: met-at-backfill
    Then the sync gives a met criterion of this repository whose issue closed first one met-at comment

  @AC31
  Scenario: cited-tests
    Then this repository's records cite tests that exist, and the scenario run includes every one

  @AC32
  Scenario: checked-tables
    Then a checked table is checked in a scanned document

  @AC33
  Scenario: checked-lists
    Then a checked list is checked in a scanned document

  @AC34
  Scenario: checked-task-lists
    Then a checked task list is checked in a scanned document

  @AC35
  Scenario: checked-outlines
    Then a checked outline is checked in a scanned document

  @AC36
  Scenario: table-keys
    Then a keyed table is checked in a scanned document

  @AC37
  Scenario: vale-export
    Then a use_instead word is checked in the glossary

  @AC38
  Scenario: scope-review
    Then the scope review reports actual candidates and runs in CI

  @AC39
  Scenario: repeated-steps
    Then the Gherkin in a scanned document is checked for repeated setup

  @AC40
  Scenario: cut-frontmatter-values
    Then the frontmatter of a scanned document is checked for values that a comment cuts
