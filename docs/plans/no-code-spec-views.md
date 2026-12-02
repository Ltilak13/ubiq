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
    status: done
    review:
      by: Claude Code agent (automated review; no human has confirmed it)
      note: "PR #164 merged the support matrix as records: Python versions and per-feature requirements are records, and support_check reports a view that disagrees with them as E017 (tests/test_support.py passes on main)."
      at: 7840c658c2fd0d7fcfd3004490b0e5053292939a
      date: '2026-11-30'
  release-quick-start:
    issue: 216
    requires: []
    pr: 232
    status: done
    review:
      by: Claude agent (automated review; no human has confirmed it)
      note: "PR #232 reconciled the quick start, query guide, and inventory walkthrough with the release, and added scripts/check_release_docs.py, which release-version.yml runs before tagging: every install pin must equal the release tag, and the checked guides must not call a feature unreleased. tests/test_release_version.py covers a stale pin and an unreleased claim, and the v0.16.0 and v0.16.1 release runs passed the check. The documented `ubiq query --root examples/inventory --id REQ-RELEASE --outgoing --relation verified_by` resolves to the acceptance record on main."
      at: 4416fc476b23838c8e57f1d211ed47f021078ef5
      date: '2026-12-01'
  diagram-accessibility:
    issue: 224
    requires: []
    pr: 254
    status: done
    review:
      by: Claude agent (automated review; no human has confirmed it)
      note: "PR #254 emits accTitle and accDescr from `ubiq graph --format mermaid` and the dogfood generator, and gives every Mermaid block in the repository both lines. The mermaid-accessibility feature tracks the same issue and is proved by its three scenarios in src/ubiq/features/mermaid-accessibility.feature, which tests/scenarios/test_feature_scenarios.py binds; tests/test_mermaid_accessibility.py fails on a block missing either line."
      at: aa1213bc38f6113aea0ad35bf345935b3652a13f
      date: '2026-12-01'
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
