---
name: reference-interpreter
question: 137
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-19
by: proposed in a Claude Code session on 2026-12-19, for step reference-interpreter of plan reference-interpreter
built: false
options: [each emitter defines its own semantics, a written semantics only, a reference interpreter plus differential tests, a proof per emitter]
outcome:
  - "Ubiq core owns one reference interpreter of the compiled form, the IR of [decision 0011](0011-compiled-form.md). The interpreter is the definition of each IR operation. A written description of an operation explains the interpreter, and where they differ, the interpreter is right and the description is the defect."
  - "Each operation that makes a value of a type checks that the value stays in the type. \"Decrease\" is the first case: when the result is below the minimum of its type, the operation fails with an out-of-type error that the IR declares for the operation. It does not stop at the minimum, and it does not go below it. A module's own errors stay separate from out-of-type errors."
  - "Every emitter (Python and Lean today, later TypeScript or Rattle) is tested against the interpreter by differential tests: for the same module, start state, and action sequence, the emitted code and the interpreter return the same state, the same module error, or the same out-of-type error. The inputs are generated: every action sequence up to a bounded depth, or random sequences from a property-test library."
  - "An emitter that cannot express an out-of-type error must emit a check that makes it unreachable, such as a guard or a theorem that the compiler states. The differential test fails an emitter that maps the error to a value, as Lean's `Nat` subtraction does."
  - "The engine that runs an `interpreted` function ([decision 0009](0009-function-forms.md)) is this interpreter. An interpreted function's run is the same run that the differential tests compare emitters to."
  - "A proof that an emitter is correct remains possible, and it is stated against the interpreter. The interpreter does not need it, and no emitter waits for it."
---

# One reference interpreter defines each IR operation

## The question

The [markdown compiler prototype](../research/markdown-compiler.md#what-lean-found) emits Python
and Lean from one record. With the stock guard deleted, the two targets disagree about one
step, "Decrease the available units of the item by the quantity". Python's `int` goes to −1
units, and the schema check fails. Lean's `Nat` subtraction stops at 0, so "never negative"
still holds by type, and the fault is hidden. Each emitter gave "decrease" the meaning of its
target language, so the record had two meanings and nothing said which one was right.

The research concluded that the IR must define "decrease" once. This decision says where that
definition lives and how each emitter is held to it.

## Options

- **Each emitter defines its own semantics.** This is what the prototype does. Each target is
  natural to write, but the meaning of a record depends on the target, and the Lean case shows
  that a target can hide a fault that another target shows.
- **A written semantics only.** A document defines each operation, and each emitter author reads
  it. Nothing runs the document, so an emitter can drift from it, and only a review finds the
  drift.
- **A reference interpreter plus differential tests.** This is the outcome. One program runs the
  IR and defines each operation. Each emitter is tested against it on generated inputs. A new
  target needs a new emitter and the same differential test, not a new proof.
- **A proof per emitter.** Each emitter is proved to preserve the meaning of the IR. This is the
  strongest guarantee, but it needs a formal semantics to prove against, a proof assistant, and
  one proof for each target. The formal semantics is the interpreter again, written in the proof
  assistant's language.

## Why an interpreter

[Rattle](https://github.com/anthropics/rattle) proves its example compiler, `exprc`, correct
against an interpreter. Its README says that defining correctness "requires defining what a
source program means", and it defines that meaning with an interpreter written in ordinary
Rattle code. The theorem is the contract of `compile`: the generated program prints exactly
what the interpreter returns.

The interpreter is the part that every option needs. A proof per emitter states its theorem
against it. A written semantics describes it. Differential tests compare each emitter to it.
With the interpreter in ubiq core, each emitter has one reference instead of one proof, and a
later proof for one emitter can use the same reference. The differential tests run with no
proof assistant, so a check of an emitter needs no agent and no Lean.

## The engine for an interpreted function

[Decision 0009](0009-function-forms.md) says that an engine runs the procedure of an
`interpreted` function, and that the run can be what ships or the model that generated code
must match. It does not name the engine. This decision names it: the engine is the reference
interpreter.

A second engine would need its own differential test against the interpreter, so it would add
one more meaning to keep equal. With one engine, the run that ships for an interpreted function
and the run that tests compare emitters to are the same run. A function then moves from
`interpreted` to `generated` when its emitted code passes the differential test, which is the
check that decision 0009 asks for between forms.

## What changes

- The compiled form gets one program that runs it. It defines each operation, including the
  out-of-type error of "decrease".
- Each emitter gets a differential test. A test generator makes the inputs from the literals in
  the record, as the prototype's bounded check does today.
- The [prototype](../research/prototypes/markdown-compiler/README.md) gets an interpreter of
  its IR and a differential test against its Python model, in the plan step that builds this
  decision.

## Not decided here

- When the interpreter moves into ubiq core. The compiled form does not exist in ubiq yet:
  [decision 0011](0011-compiled-form.md) chose to export it, and `ubiq export ir` is not built.
  The prototype interpreter stays research code until the compiled form is built.
- The host language of the interpreter, and its speed. An interpreted function that ships may
  need a faster engine. That engine is then an emitter, and it passes the same differential test.
- The full list of operations and their out-of-type errors. "Decrease" is the first. Each
  operation that the compiled form adds defines its own when it is added.
- What a missing map entry reads as. The prototype reads it as 0, as the generated Python model
  does. That is the minimum of `count`, not a rule for every type.
