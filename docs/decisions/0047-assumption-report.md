---
name: assumption-report
question: 75
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-19
by: proposed in a Claude Code session on 2026-12-19, for step assumption-report-decision of plan assumption-report
built: false
options: [report no assumptions, describe the assumptions in prose only, generate an assumption list for each module, keep a single repository-wide page only]
outcome:
  - "Next to the strength of each result ([decision 0030](0030-evidence-citations.md)), the compiler's output lists what the result assumes: the context Γ of `Γ ⊢ φ`. A result holds only if each item in its list is true."
  - "The list names the contract of each `bound` function ([decision 0009](0009-function-forms.md)) that the result depends on. The compiler takes that contract as given and checks nothing behind it."
  - "The list names each procedure that says \"This procedure may not end.\" ([decision 0010](0010-total-procedures.md)). Only tests check such a procedure, so the list shows where only tests stand."
  - "The list gives the depth and the argument values of each bounded check, so a reader can see how far the check looked."
  - "The compiler writes the list as JSON for each module, from the same parse that writes the other outputs. Items are listed, never merged or ranked, as strengths are."
  - "A trusted-base page for the Markdown compiler lists each part that the compiler trusts and does not check, such as the grammar, the English morphology, each emitter, the property-test generator, and each test runner, and what a bug in each part would let through."
---

# List what each compiled result assumes

## The question

[Decision 0030](0030-evidence-citations.md) gives each citation one strength: `example`,
`bounded`, `model`, or `proof`. A strength says what kind of check passed. It does not say
what the check took as given. A proof of a rule about `reserve` that calls a hand-written
payment adapter is a proof only if the adapter keeps its contract. A bounded check at depth 3
says nothing about the fourth action. A procedure that may not end has no termination proof
at all.

In logic, a result is written `Γ ⊢ φ`: from the assumptions Γ, the claim φ follows. The
strength describes the `⊢`. This decision makes Γ visible.

`question` is #75, the issue of criterion AC3 of the
[checkable contracts and evidence goal](../goals/checkable-contracts-evidence-goal.md#acceptance-evidence),
which asks that each completion claim identify its scope and its unresolved gaps. `closes` is
false: the issue is closed as not planned, and this decision settles a part of the criterion.

## How Rattle does it

Rattle is a verified Rust-like language ([Rattle](https://github.com/anthropics/rattle), at
commit 3237c14). Its threat model, `rattle/docs/THREAT_MODEL.md`, does two things that this
decision copies:

- **Foreign code.** Each foreign function's contract becomes an axiom. After it verifies a
  program, Rattle prints these axioms and writes them to a file next to the verdict, and the
  threat model tells the reader to read them, because one false axiom voids every guarantee.
- **What is trusted.** One page lists each part of the toolchain that the proofs do not
  cover, such as the proof checker's kernel, the front end, the machine model, and the build,
  and what a bug in each part would break. Rattle also says that it makes no guarantee for a
  program built without proofs.

A `bound` function is the foreign function of a module record: hand-written, with a contract
in the record. A procedure that may not end is the part of a module that is built without
proofs.

## Options

- **Report no assumptions.** The strength stays the only label. A reader cannot tell a proof
  that rests on an adapter from one that does not, and nothing shows a shallow bounded check.
- **Describe the assumptions in prose only.** The module's Rationale section says which
  adapters and checks it relies on. Nothing fails or changes when an adapter is added and the
  prose is not updated.
- **Generate an assumption list for each module.** The compiler reads the facts from the
  record it already parses: `form: bound` on a function, the sentence "This procedure may not
  end.", and the depth of the bounded check. The list cannot drift from the record, because the
  same parse writes it.
- **Keep a single repository-wide page only.** One page, like Rattle's "What is trusted",
  lists the toolchain. It covers the compiler, but it cannot name the adapters of one module.

This decision takes the third option for each module, and adds the repository-wide page for
the toolchain, because the two answer different questions: what this module assumes, and what
every module assumes.

## What the list holds

| Item | Read from | Means |
| --- | --- | --- |
| Adapter contract | A function with `form: bound` | Its parameters, result, errors, and any stated conditions are taken as given. |
| Procedure that may not end | The sentence "This procedure may not end." | No termination proof. Only scenarios and property tests check it. |
| Bounded check | The rules that the check covers, its depth, and the values of each argument type | Every sequence of actions up to the depth, over those values, kept the rule. |

The page of the trusted base lists the parts that no module names, because every module
shares them.

## What is not decided

- The format of the compiled form. The list is part of it, so its final shape waits on
  `ubiq export ir` ([decision 0011](0011-compiled-form.md)). The prototype writes its own JSON.
- How the list shows that one result depends on an adapter and another does not. The
  prototype says which scenarios use each adapter's phrase. A rule that quantifies over every
  action depends on every adapter.
- Whether a total procedure may call a procedure that may not end. Decision 0010 leaves this
  open, and the list only reports it.
- Whether `ubiq check` warns when a module gains an adapter or loses depth. This decision only
  makes the list. A later decision can make a change to it fail a check.
- Axioms that a Lean proof opts into, and `sorry`. The Lean file shows them. The list may
  include them later.
- How a stated condition of an adapter is written in English. The prototype uses plain
  `requires` and `ensures` sentences in the frontmatter.
