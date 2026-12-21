---
name: logic-parity
status: active
steps:
  logic-parity:
    requires: []
    branch: claude/logical-form-decision
    base: main
    pr: 979
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision logic-parity by merging pull request 979."
      at: f77b58a35d38f93119f838d90e83d155c2ed3829
      date: 2026-12-21
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  logic-parity-prototype:
    requires: [logic-parity]
    branch: claude/logical-form-prototype
    base: claude/logical-form-decision
    pr: 978
    checks:
      - tests/test_logic_parity_prototype.py:
          - test_each_construct_means_its_predicate_on_every_model
          - test_every_and_if_then_agree_on_every_model
          - test_quantifier_order_changes_the_meaning
          - test_a_sentence_whose_scope_or_type_cannot_be_fixed_is_refused
          - test_and_or_binding_follows_ace
          - test_each_sentence_renders_as_a_gherkin_rule_with_its_phrases
          - test_the_gherkin_parser_accepts_the_rendering
  logic-parity-grammar:
    requires: [logic-parity-prototype]
  logic-parity-gherkin-rules:
    requires: [logic-parity-grammar]
---

# Plan: give the controlled English the reach of first-order logic

A module record states its rules in controlled English. This plan makes that English able to
express each construct of first-order logic, with one meaning that Lean, Python, Gherkin, and
JSON Schema keep. People and agents read and write only the English. Ubiq shows no logical
notation.

[Decision 0045](../decisions/0045-logic-parity.md) holds the parity table: each construct, its
English form, its meaning, and its status. It is `proposed`: the pull request that adds it and
this plan is the proposal, and the steps stacked above it are its prototype
([propose and accept a decision](../decisions/README.md#propose-and-accept-a-decision)).

## Steps

- `logic-parity`: The owner accepts [decision 0045](../decisions/0045-logic-parity.md) by
  merging its pull request.
- `logic-parity-prototype`: A throwaway parser in the
  [Markdown compiler prototype](../research/prototypes/markdown-compiler/README.md) reads the
  sentences of the parity table over a small finite domain. For each construct, the sentence
  means the same as a hand-written predicate on every model of that domain. It is research
  code, not part of the ubiq package.
- `logic-parity-grammar`: The compiler's Lark grammar reads each construct that the decision
  adds, and refuses a sentence whose scope it cannot fix.
- `logic-parity-gherkin-rules`: The compiler writes each rule as a Gherkin `Rule:` block whose
  title is the rule's sentence, with the `@invariant` tag on rules that hold after every
  action, once the pinned Gherkin version is known to accept that tag.

## Step map

<details>
<summary>Dependency diagram</summary>

Arrows point from prerequisites to the steps they unlock. Refresh this view with
`ubiq maps --write`.

<!-- ubiq:map preset=plan-prerequisites base=0e3f9622fad0 -->
```mermaid
flowchart LR
  accTitle: Which logic-parity steps wait on which?
  accDescr {
    logic-parity has 4 steps.
    No prerequisites: logic-parity.
    logic-parity-gherkin-rules waits on logic-parity-grammar.
    logic-parity-grammar waits on logic-parity-prototype.
    logic-parity-prototype waits on logic-parity.
    Nothing waits on logic-parity-gherkin-rules.
    Implemented by pull requests: logic-parity (#979) and logic-parity-prototype (#978).
  }
  step_1["logic-parity"]
  step_2["logic-parity-gherkin-rules"]
  step_3["logic-parity-grammar"]
  step_4["logic-parity-prototype"]
  pr_979["Pull request #35;979"]
  pr_978["Pull request #35;978"]
  step_3 --> step_2
  step_4 --> step_3
  step_1 --> step_4
  step_1 -->|implemented by| pr_979
  step_4 -->|implemented by| pr_978
  click pr_979 "https://github.com/Ltilak13/ubiq/pull/979"
  click pr_978 "https://github.com/Ltilak13/ubiq/pull/978"
```

**Open the records**

- [Pull request #979](https://github.com/Ltilak13/ubiq/pull/979)
- [Pull request #978](https://github.com/Ltilak13/ubiq/pull/978)
<!-- /ubiq:map -->

</details>
