# Rattle and the Markdown compiler

Status: research. This document compares Anthropic's Rattle with ubiq and
with the planned [Markdown compiler](markdown-compiler.md). It proposes no
decision and changes no record. The ideas in
[what to take from Rattle](#what-to-take-from-rattle) are candidates for steps
of the [code-records-decisions plan](../plans/code-records-decisions.md), and
each one needs its own decision first.

## Sources and limits

I read these files of the
[Rattle repository](https://github.com/anthropics/rattle) at commit
`3237c1496bb7566637d2bacf51c67d8c984d4e56` (2026-12-17):

- [README.md](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/README.md)
- [rattle/docs/THREAT_MODEL.md](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md)
- [rattle/examples/exprc/README.md](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/examples/exprc/README.md)

I did not build Rattle or run any of its proofs. Its performance claims and
the claims about its demonstrations come from its README, and nothing here
checks them. Rattle is a research preview. Its README says that it is not
maintained, not security audited, and has known holes.

## What Rattle is

Rattle is a Rust-like, dependently typed language. Each function has
`requires` and `ensures` contracts, written in AnTT, a proof assistant that
ships with it. The compiler turns a contract into proof obligations over MIR,
its intermediate representation, which has a formal semantics. Verified
backends lower MIR to an x86 Linux executable, and each backend proves that it
keeps the program's meaning. The proofs end at a formal model of x86 and
Linux.

Rattle trusts its front end, because the surface language has no formal
semantics. Its threat model lists everything else it trusts: the AnTT kernel,
the definitions, the machine model, the driver, the build, and the contract of
each foreign function, which becomes an axiom.

## Ubiq and Rattle side by side

| | Rattle | Ubiq |
| --- | --- | --- |
| What it checks | Programs | Records: goals, plans, decisions, glossary terms, and skills |
| What a pass means | A proof that the executable meets its contract | A [listed check](../checkable-prose.md#the-mechanisms) passed |
| Contract language | AnTT | Frontmatter with JSON Schema, CUE, Gherkin, and Vale |
| What stays judgment | The contracts and specifications, which a person must review | Whether a definition is true, a rule is wise, or a scenario states the intent |
| Role of a model | Models write proofs. AnTT checks them. | Agents write records. No check needs a model. |

Two ideas are the same in both. A machine decides each claim that it can, and
the project names what is still trusted. Rattle names it in its threat model.
Ubiq names it in the "A person still judges" column of
[what ubiq makes checkable](../checkable-prose.md#the-mechanisms), and W014
reports an untestable review that gives no reason.

## Shared design choices

The Markdown compiler is accepted in part and not built. Several of its
decisions have a counterpart in Rattle:

| Markdown compiler | Rattle |
| --- | --- |
| [Total procedures](../decisions/0010-total-procedures.md): total by default, a loop names a measure or a limit, and "This procedure may not end." gives up proofs | `#[total]` proves termination. A program built without proofs has no guarantees. |
| [Compiled form](../decisions/0011-compiled-form.md): Lark parses the English into a typed IR | The front end lowers source to MIR. The front end is trusted, and proofs are about MIR. |
| [Function forms](../decisions/0009-function-forms.md): an `interpreted` procedure can be the model that generated code must match | The specification of the verified compiler example is an interpreter. Its theorem says that the emitted bytes print what the interpreter returns. |
| The rule sentence owns the statement, and a proof file owns the proof ([what a rule becomes](markdown-compiler.md#what-a-rule-becomes)) | Specifications cannot depend on `proofs/`. |
| A bound function connects through a hand-written adapter | A foreign function's contract is an axiom |

## The redundancy that each design removes

Rattle has two sources for each function: the code and its AnTT contract. A
proof connects them. Rattle needs both, because its code is hand-written for
speed, and a contract that only restated the code would prove nothing.

A `generated` function in the Markdown compiler has one source, the English.
The code, the schema, the scenarios, and the Lean statements are all derived
from it. No proof that the code matches the specification is needed, because
there is no second source to match. The obligation moves to the compiler, which
is trusted, as Rattle trusts its front end.

This is the same engineering move as agentless checks. Ubiq keeps a model out
of the path that decides a result: a model can draft a record, but only a
command decides whether it passes. The Markdown compiler keeps a prover out of
the path that a module needs. Lean
[stays optional](markdown-compiler.md#depth-and-evidence) and runs only for a
module that uses it. In both cases the costly part becomes an aid to the
author, and a person or a CI runner can reproduce every required result
without it.

What remains to prove is a property of the specification itself, such as a
conservation rule. That is a question about the English, not about whether the
code matches it.

A `bound` function keeps two sources: hand-written code and its record. That
redundancy stays, and phrases, scenarios, and property tests check it. They do
not prove it.

## What a core without a prover can decide

Each rule gets the cheapest check that decides it, and its result records the
strength of that check:

| Mechanism | Decides | Needs a prover |
| --- | --- | --- |
| A type or a schema bound | A bound on a value, and the failure frame ([what a rule becomes](markdown-compiler.md#what-a-rule-becomes)) | No |
| The three loop forms | Termination, when each loop goes over a finite list, decreases a declared measure, or has a fixed limit | No, if the measure check stays syntactic ([below](#what-to-take-from-rattle)) |
| A reference interpreter and differential tests | That each emitter keeps the meaning of the IR, on the inputs that the tests generate | No |
| A bounded check | A rule, on every state that a few actions reach, to a stated depth | No |
| A property test | A rule on a hand-written implementation, on generated inputs | No |
| A theorem in Lean | A rule on every reachable state | Yes, and it is optional |

## What it gives up

The prototype already shows the cost. Lean found an
[unstated invariant](markdown-compiler.md#what-lean-found): the conservation
rule needs each label to name at most one reservation. No short sequence of
actions reaches the state that breaks it, so the bounded check never visits
that state. Only a proof by induction asks for the missing lemma. A core with
no prover can miss a fault of this kind, and it must say so by reporting the
depth of each bounded check.

Rattle also verifies its backends. The Markdown compiler would test its
emitters. A bug in an emitter that the tests do not reach would ship, and the
compiler would still report that the rule holds. The trusted base is larger,
and it must be written down.

## What to take from Rattle

These are candidates, not decisions:

1. **One meaning for each IR operation, defined by a reference interpreter in
   core.** Lean and Python disagree on subtraction below zero
   ([what Lean found](markdown-compiler.md#what-lean-found)). An interpreter
   that core owns defines each operation once. Each emitter is then tested
   against it, as Rattle states its compiler theorem against an interpreter.
   The tests replace one proof for each target with one interpreter for all
   targets.
2. **A trusted-base page for the compiler.** Rattle's threat model lists what
   is trusted and its known holes. The compiler's page would list Lark, the
   grammar, inflect, each emitter, Hypothesis, and each test runner, and what a
   bug in each one would let through.
3. **A syntactic check of each measure.** "The X decreases each time." can be
   checked without a proof if X is a declared field whose type has a minimum,
   and every path through the loop body has a step that lowers X. A guard
   before that step discharges the range obligation. A measure that the check
   cannot read is an error, not a proof obligation.
4. **Print the assumptions.** Rattle prints the axiom of each foreign function
   after it verifies a program. A bound adapter plays the same part, and
   `ubiq check` could list the adapter contracts that a result depends on.
5. **Report what gave up proofs.** A procedure that says "This procedure may
   not end." is like a Rattle program built without proofs. The check output
   could list such procedures, so that a reader sees where tests alone stand.

## Not decided here

- Whether any candidate above becomes a step of a plan.
- Whether ubiq should emit Rattle as a target. Rattle supports only x86-64
  Linux, needs Bazel, and its README says that it is not maintained.
- How the reference interpreter relates to the engine that runs an
  `interpreted` function. They may be the same engine.
