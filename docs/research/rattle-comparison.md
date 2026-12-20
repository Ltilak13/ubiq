# Rattle and the Markdown compiler

Status: research. This document compares Anthropic's Rattle with ubiq and
with the planned [Markdown compiler](markdown-compiler.md). It proposes no
decision and changes no record. The ideas in
[what to take from Rattle](#what-to-take-from-rattle) are candidates for steps
of the [code-records-decisions plan](../plans/done/code-records-decisions.md), and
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

## Logic notation

A rule in a record is a proposition. Three symbols of logic separate what the
checks of the Markdown compiler establish:

| Symbol | Reading | Level | In ubiq |
| --- | --- | --- | --- |
| `φ → ψ` | If φ, then ψ. | In a sentence | A rule's English. The [Attempto research](attempto-controlled-english.md#construct-table) maps "if … then", "every", "no", and "a" to `→`, `∀`, `¬`, and `∃`. |
| `Γ ⊢ φ` | φ follows from the assumptions Γ by the rules of a proof. | About a proof | A Lean theorem. Γ holds the rules that the record states and the contracts of its adapters. |
| `M ⊨ φ` | φ is true in the model M. | About truth | A check that runs: a scenario, a bounded check, or a property test |

`→` is also the arrow of a Lean signature, such as
`Stock → Item → Except Failure Stock`. The
[Markdown compiler](markdown-compiler.md#functions-are-values) uses this link,
the Curry–Howard correspondence.

The strengths of [decision 0030](../decisions/0030-evidence-citations.md) map
to these symbols:

| Strength in decision 0030 | Judgment |
| --- | --- |
| `example`, a pytest node id | `M ⊨ φ` for the models that the test builds |
| `bounded`, a Kani harness | `M ⊨ φ` for every model up to a bound |
| `model`, a TLA+ model | `M ⊨ φ` for every state of a finite model |
| `proof`, a Lean theorem or a Bend law | `Γ ⊢ φ`, so φ is true in every model of Γ |

The notation also says what Lean found in the
[prototype](markdown-compiler.md#what-lean-found). Conservation was true in
every state that the bounded check reached, but `Γ ⊬ φ`: the property is not
inductive. The rule "each label names at most one reservation" was missing
from Γ, and a proof attempt asked for it.

The symbols are a printed view, not an edited source. The English stays the
source ([decision 0008](../decisions/0008-english-source.md)), and the IR
already has one meaning and several notations
([one model, several notations](markdown-compiler.md#one-model-several-notations)).
A printed logical form under each rule lets a reviewer check that the
compiler read the sentence as its author meant it.

Three kinds of logic are outside the current design:

- Temporal logic. "Never" and "always" are safety properties (`□`), which a
  rule can state. "Eventually" (`◇`) is liveness, which no rule can state.
  Rattle lists liveness as an open question too.
- Deontic logic: "must", "may", and "should". The Attempto pages give no rules
  for modal words, but most of this repository's agent instructions use them.
- Hoare triples, `{P} f {Q}`. These are Rattle's `requires` and `ensures`. A
  precondition step ("If …, fail with …") and the rules of a record already
  give a function this shape.

## Ubiq as the interface to Rattle

Ubiq could be the readable source of a Rattle crate, and Rattle could prove
the code against it. The interface is the compiled form of
[decision 0011](../decisions/0011-compiled-form.md). A Rattle backend adds an
emitter on one side of it and a reader on the other:

```mermaid
flowchart LR
    accTitle: How would ubiq records reach Rattle and come back?
    accDescr: Ubiq parses an English record into the compiled form. An emitter writes a Rattle crate from it. The Rattle build verifies the crate. A reader turns the verdict into diagnostics on English lines and evidence on criteria.
    R["English record"] -->|ubiq| IR["Compiled form, JSON"]
    IR -->|emitter| C["Rattle crate"]
    C -->|Rattle build| V["Verdict"]
    V -->|reader| D["Diagnostics and evidence"]
    D -.-> R
```

The [Rattle guide](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/GUIDE.md)
describes a crate in terms that match a module record:

| Module record | Rattle crate |
| --- | --- |
| Glossary terms and their definitions | `specs/*.antt`, where a crate defines the vocabulary of its contracts |
| Types and limits, such as `minimum` | Structs and enums, with a `ghost` invariant field |
| A signature and its declared errors | A `fn` signature that returns a `Result` |
| Rules | `ensures` clauses, type invariants, or lemmas |
| Total by default, or "This procedure may not end." | `#![total]`, or `#[partial]` |
| "The X decreases each time." | A measure in `proofs/Invariants.antt` |
| Scenarios | `#[test]` functions, which a Rattle build verifies |
| A `generated` procedure | The function body |
| A `bound` function | Hand-written code. Ubiq writes only its contract. |

The layer has four parts:

1. An emitter that writes `src/` contracts, `specs/`, tests, and
   `BUILD.bazel` from the compiled form. It is one more target of the
   generator.
2. A source map from each generated name to the record and line that it comes
   from, so that a failed goal names an English sentence.
3. A reader of the verdict. A Rattle build prints each open goal with what is
   known there, and the axioms that the program depends on. The reader turns
   them into diagnostics and into evidence with the strength `proof`, under
   Rattle's trusted base and the printed axioms.
4. An ownership rule. Generated files are read-only, by the
   [fact homes policy](../policies/fact-homes.md#derived-files). People and
   agents own `proofs/` and hand-written bodies. An edit to the English
   changes the statements, and AnTT then rejects a proof that no longer fits.

The hard parts:

- A rule of a module holds for every reachable state, but a Rattle contract
  belongs to one function. An invariant becomes a type invariant on the state
  and an `ensures` clause on each action. A rule about two calls, such as
  idempotence, needs a lemma.
- In a contract, a `u8` is a natural number, and each operator in the code
  creates an obligation against overflow. The IR must define each operation
  once (candidate 1 above).
- Two front ends are trusted: English to the IR, and Rattle source to MIR. A
  printed logical form is how a person checks the first one.
- Rattle is a research preview that runs only on x86-64 Linux, needs Bazel,
  and takes hours to build. It stays an optional backend, as Lean is.

## Not decided here

- Whether any candidate above becomes a step of a plan.
- Whether ubiq should emit Rattle as a target. Rattle supports only x86-64
  Linux, needs Bazel, and its README says that it is not maintained.
- How the reference interpreter relates to the engine that runs an
  `interpreted` function. They may be the same engine.
