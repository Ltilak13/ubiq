# Trusted base of the Markdown compiler

This page lists each part that the Markdown compiler trusts and does not check, and what a bug
in each part would let through. A result of the compiler holds only if these parts are correct,
and only under the assumptions that the module's own assumption list names
([plan assumption-report](../../../plans/assumption-report.md)).

The page follows the "What is trusted" section of Rattle's threat model
(`rattle/docs/THREAT_MODEL.md` in [Rattle](https://github.com/anthropics/rattle), at commit
3237c14). Rattle trusts its proof checker, its front end, its definitions, its machine model,
and its build, and it names what a bug in each would break. This page does the same for
[compile.py](compile.py) and for the parts that the
[design](../../markdown-compiler.md#architecture) adds later.

This is research for a throwaway prototype. Nothing here is a guarantee of the ubiq package.

## What a result means

[english_source.py](english_source.py) reads the English of one module record and writes its
frontmatter. The compiler reads the record and writes a feature file, a JSON Schema, symbol records,
a Python model, and a Lean file. It runs the scenarios and a bounded check on the Python model.
Lean checks the Lean file. Each output is one claim about the record:

- A scenario passed: the model did what the example says, for those values.
- A bounded check passed: every sequence of actions up to the depth, over the values that the
  record names, kept the rule.
- A theorem was proved: Lean accepted a proof that the generated Lean function keeps the rule.

Each claim is about a generated artifact, not about the English. If the front end or an emitter
reads the English wrongly, the claim is true of the wrong program. This is the same limit that
Rattle states for its front end: its proofs are about MIR, not the source as you read it.

## What is trusted today

| Part | Module | What a bug would let through |
| --- | --- | --- |
| English source | `english_source` (english_source.py) | A Definitions sentence written to the frontmatter with a value that the English does not say, such as a minimum or an error that it drops. The schema binding checks only the form of the frontmatter, and every output then describes that value. |
| Frontmatter writer and parser | `yaml` (PyYAML) | A type, phrase, or instance written or read with a different value than the record shows. Every output then describes that value. |
| Sentence patterns | `re`, in compile.py | A sentence that matches the wrong pattern, or a pattern that drops a word, compiles to a step or rule that the English does not say. The compiler checks words against the lexicon, but it does not check that a match keeps the meaning. |
| Feature emitter | `Module.feature` | A scenario step that differs from the record. The Gherkin parser only checks the syntax. |
| Gherkin parser | `gherkin` (gherkin-official) | A feature file that parses with steps in another order or with lost steps. The generated file would still look correct. |
| Schema emitter | `Module.json_schema` | A type with a weaker or stronger constraint than its record entry. A rule that "holds by type" would then hold for the wrong type. |
| Schema validator | `jsonschema`, `referencing` | An instance or a symbol record that is accepted but does not fit its schema. The bounded check also uses it to check each reached state. |
| Symbol emitter | `Module.symbols` | A function contract with wrong parameters, result, or errors. Code that is checked against that contract is checked against the wrong one. |
| Python emitter | `Module.python` | A model that differs from the procedure. Every scenario run and every bounded check is about that model. |
| Scenario runner | `Module.run_scenarios` | A failed scenario that reports a pass, for example a step that it skips. |
| Bounded check | `Module.explore` | A rule that reports a pass but was not checked on every reached state, or a depth or a set of values that is smaller than the report says. |
| Lean emitter | `Module.lean` | A theorem whose statement says less than the rule. Lean then proves the weaker statement. A changed emitter can also break a proof while the rule still holds. |
| Lean | Lean 4.36.0 kernel and elaborator | A false theorem accepted. The scenario checks use `native_decide`, so they also trust Lean's compiler and the axiom `Lean.ofReduceBool`. |
| Python | CPython 3.10 or later | The model run differs from what the Python source says. The arithmetic of the two targets already differs: Lean's `Nat` subtraction stops at 0, and Python's goes below 0. |

The compiler does not check the English for meaning. A rule that is stated wrongly is proved as
stated. You still need to read the Rules, Procedures, and Scenarios sections of the record, as
Rattle says you still need to read its contracts.

## What the design adds

The [design](../../markdown-compiler.md#architecture) and
[decision 0011](../../../decisions/0011-compiled-form.md) add these parts. The prototype does not
use them yet. Each one joins the trusted base when it arrives.

| Part | Module | What a bug would let through |
| --- | --- | --- |
| Grammar | `lark` (Lark) | The same as the sentence patterns above: a parse tree that the English does not say. A grammar that is too wide accepts a sentence with two meanings and picks one. |
| English morphology | `inflect` | A plural or a verb form read as another word. "reservations" could name a different term than "reservation", or a term could be missed and a rule could quantify over nothing. |
| Property-test generator | `hypothesis`, `hypothesis-jsonschema` | Inputs that never reach the case that breaks a rule. A property test that passes says only that no generated input broke it. |
| Step bindings and test runners | `pytest`, `pytest-bdd`, Cucumber | A scenario bound to the wrong step, or a test reported as passed that did not run. |
| Compiled form | `ubiq export ir` | Every generator reads the same wrong tree. One bug in the front end then reaches every target. |

## What is not trusted

The hand-written proofs in [proofs/](proofs/) are not trusted, because Lean checks each one
against the theorem that the Lean emitter writes. A wrong proof fails. This is how Rattle treats
its borrow checker and proof generator: the proof checker checks their output.

The diagnostics of the compiler, such as an unknown word or a step that matches no pattern, are
not part of the base either. They refuse some wrong records. A record that they accept can still
say something that its author did not mean.

A hand-written adapter is not on this page, because each module names its own. Its contract is
an assumption of that module, and the assumption list of the module names it, as Rattle prints
the contract of each foreign function after it verifies a program.
