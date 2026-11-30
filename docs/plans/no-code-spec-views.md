---
name: no-code-spec-views
status: proposed
issue: 64
trunk: main
steps:
  check-authored-diagrams:
    issue: 128
    requires: []
  generate-record-diagrams:
    issue: 129
    requires: []
  generate-schema-diagrams:
    issue: 130
    requires: []
  diagnostic-table:
    issue: 144
    priority: P3
    requires: []
  runtime-support-matrix:
    issue: 153
    requires: []
    pr: 164
  release-quick-start:
    issue: 216
    requires: []
  diagram-accessibility:
    issue: 224
    requires: []
---

# Checked views of repository facts

The [[goal:no-code-spec-goal]] calls for each fact to have one home.
The diagram work checks or generates Mermaid from record and schema data.
The diagnostic table and runtime support matrix apply the same rule to
Ubiq's specification, release metadata, and CI.

The release quick start should install the tagged version and describe the queries
that version supports. Exercise the documented inventory relationship query with
the tagged package to catch drift between the README, query guide, and example.

Mermaid diagrams carry `accTitle` and `accDescr`, as the
[fact homes policy](../policies/fact-homes.md) asks. The generators emit them and a check
fails a block that lacks either (#224).
