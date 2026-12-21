---
name: self-adoption-goal
status: done
summary: Ubiq's own records checked by ubiq, with scenarios as the evidence
criteria:
  AC1:
    scenario: true
    adopts: catalogs
  AC2:
    scenario: true
    adopts: change-review
  AC3:
    scenario: true
    adopts: composition-edges
  AC4:
    scenario: true
    adopts: criterion-scenarios
  AC5:
    scenario: true
    adopts: cross-repository-composition
    exemption_reason: Ubiq owns its corpus and has no external reusable records; revisit
      when the first is needed.
  AC6:
    scenario: true
    adopts: decision-records
  AC7:
    scenario: true
    adopts: feature-planning
  AC8:
    scenario: true
    adopts: field-links
  AC9:
    scenario: true
    adopts: field-refs
  AC10:
    scenario: true
    adopts: frontmatter-schemas
  AC11:
    scenario: true
    adopts: github-sync
  AC12:
    scenario: true
    adopts: glossary
  AC13:
    scenario: true
    adopts: graph-blocks
  AC14:
    scenario: true
    adopts: id-references
  AC15:
    scenario: true
    adopts: markdown-references
  AC16:
    scenario: true
    adopts: no-code-checks
  AC17:
    scenario: true
    adopts: overlap
  AC18:
    scenario: true
    adopts: overlays
  AC19:
    scenario: true
    adopts: plan-records
  AC20:
    scenario: true
    adopts: query
  AC21:
    scenario: true
    adopts: record-graphs
  AC22:
    scenario: true
    adopts: restated-values
  AC23:
    scenario: true
    adopts: support-matrix
  AC24:
    scenario: true
    adopts: symbol-records
  AC25:
    scenario: true
    adopts: tracking-fields
  AC26:
    scenario: true
    adopts: typed-coverage
  AC27:
    scenario: true
    adopts: adoption-scorecard
  AC28:
    scenario: true
    adopts: mermaid-accessibility
  AC29:
    scenario: true
    adopts: step-pr-drift
  AC30:
    scenario: true
    adopts: met-at-backfill
  AC31:
    scenario: true
    adopts: cited-tests
  AC32:
    scenario: true
    adopts: checked-tables
  AC33:
    scenario: true
    adopts: checked-lists
  AC34:
    scenario: true
    adopts: checked-task-lists
  AC35:
    scenario: true
    adopts: checked-outlines
  AC36:
    scenario: true
    adopts: table-keys
  AC37:
    scenario: true
    adopts: vale-export
  AC38:
    scenario: true
    adopts: scope-review
  AC39:
    scenario: true
    adopts: repeated-steps
  AC40:
    scenario: true
    adopts: cut-frontmatter-values
---

# Goal: proven self-adoption

## Objective

Every shipped feature is exercised by this repository or has an explicit, checked scope exemption.

## Acceptance evidence

Each criterion identifies one feature; its tagged scenario proves the observed use. The release additionally executes the no-code recipe on its selected source.

The [adoption report](../../.ubiq/knowledge/feature-adoption.md) explains how each release checks new shipped features and the scope exemption.
