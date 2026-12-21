---
name: compiler-checks-decisions
status: active
issue: 985
steps:
  logical-form-question:
    issue: 986
    requires: []
    pr: 979
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision logic-parity by merging pull request 979."
      at: f77b58a35d38f93119f838d90e83d155c2ed3829
      date: 2026-12-21
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  reference-interpreter-question:
    decides: reference-interpreter
    issue: 987
    requires: []
    pr: 970
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision reference-interpreter by merging pull request 970."
      at: 72e08e2b3fb7e93ddb41dfa61622dadbd81d0daa
      date: 2026-12-20
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  assumption-report-question:
    decides: assumption-report
    issue: 988
    requires: []
    pr: 976
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision assumption-report by merging pull request 976."
      at: c3dc5b6b6cd55738288c7c8843feee8c495e3d09
      date: 2026-12-20
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
  measure-check-question:
    decides: measure-check
    issue: 989
    requires: []
    pr: 973
    status: done
    review:
      by: "Ltilak13"
      note: "Accepted decision measure-check by merging pull request 973."
      at: d9e3348caee16c65613d2e09703db265ea6271fa
      date: 2026-12-20
      untestable: "A decision is the owner's judgment, and the owner's merge of its pull request is the acceptance; no test can decide it."
---

# Questions for the checks of the Markdown compiler

These questions come from comparing the planned
[Markdown compiler](../research/markdown-compiler.md) with Anthropic's Rattle, a verified
language whose compiler checks proofs down to machine code. Each question asks how the
compiler can check more of a module record without a required proof assistant, so that
people and agents can read and write the record and trust what the checks say about it.

Each step tracks one question. The sync opens an issue for each step when this plan
reaches `main`, and the decision that answers the step names that issue as its `question`.
A step is done when its decision is accepted, as in the
[code-records-decisions](done/code-records-decisions.md) plan:

- `logical-form-question`: Can the controlled English of a record express each construct of
  first-order logic, with one meaning that every target keeps, without showing logical
  notation to readers?
- `reference-interpreter-question`: Does one reference interpreter of the compiled form
  define the meaning of each operation, with each emitter tested against it, and is it the
  engine that runs an `interpreted` function?
- `assumption-report-question`: Does the compiler list what each result assumes, such as
  the contracts of hand-written adapters, the procedures that may not end, and the depth of
  each bounded check, and does a page list what the compiler trusts?
- `measure-check-question`: Can a check of the sentence alone decide that a loop measure
  decreases, with no proof, as an amendment of
  [decision 0010](../decisions/0010-total-procedures.md)?
