# Markdown as source code

Status: exploration. This document proposes a design and reports one prototype.
It adds no goal criterion and schedules no work. The open questions stay with the
[code-as-records exploration](../goals/code-records-goal.md#exploration), and the
prototype is the [Markdown compiler example](../../examples/markdown-compiler/README.md).

## The claim

A Markdown record can be a program, as a `.lean` file is. The frontmatter
declares the words: types, fields, errors, and a step phrase for each function.
The body uses only those words and a small, closed grammar. A compiler with no
model reads the record and writes the types, code, tests, and proof obligations
that it describes.

Gherkin, Lean, JSON Schema, and Python are then outputs of one source. Nobody
keeps them in step by hand, because nobody edits them.

This is the stage after linking. Ubiq resolves names today. A compiler also
checks how the names combine: which noun a verb takes, which value a field
holds, and which step follows which.

## What the prototype shows

[compile.py](../../examples/markdown-compiler/compile.py) is a throwaway
prototype. It reads one record, the
[inventory module](../../examples/markdown-compiler/inventory.md), and writes
these files with no model and no network:

| Output | Checked in this session by |
| --- | --- |
| `inventory.feature` | The official Gherkin parser (`gherkin-official`) |
| `inventory.schema.json` | The JSON Schema 2020-12 meta-schema. The record's instances validate against it. |
| `inventory.symbols.json` | Ubiq's own [symbol record schema](../../.ubiq/schemas/symbol.json) |
| `inventory_model.py` | All six scenarios pass on it. The rules hold for every sequence of up to three actions, which reaches 2,189 distinct stocks. |
| `Inventory.lean` | Not compiled. This session could not install Lean. |

Each change below is a one-line edit to the Markdown. Nothing else changes.

| Edit to the record | What reports it |
| --- | --- |
| Delete "If the reservation is released, stop." | The repeat-release scenario fails. Two rules fail with a three-step counterexample. |
| The same edit, and delete the repeat-release scenario | Every remaining scenario passes. The same two rules still fail. |
| Delete the insufficient-stock guard | C011 (a declared error that no step raises), one scenario, and the schema check on a reachable stock with −1 units |
| Lower the minimum of `quantity` to 0 | C014: "The quantity of a reservation is never zero" no longer holds by type |
| Write "avalable", "After a release", or "I cancel", or expect 3 units where another scenario expects 2 | C001 with a suggestion, C002, C004 with the nearest phrase, and C007 |

The second row is the case that
[no-code specs AC10](../goals/no-code-spec-goal.md#acceptance-evidence) asks for:
a rewrite that passes every example and breaks an invariant.

## One model, several notations

[Grammatical Framework](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/09C4B3F43447ADDB0F632C64F195BC9C/S0956796803004738a.pdf/grammatical_framework.pdf)
(GF) splits a language into an abstract syntax and concrete syntaxes. The
abstract syntax is a typed tree, built on constructive type theory. Each
concrete syntax prints the tree as one language, and the same mapping parses it
back. GF was built for controlled languages.

Use the same split here. The meaning of a record is one typed tree, the
intermediate representation (IR). Controlled English in the record is one
concrete syntax. Gherkin, Lean, JSON Schema, and Python are others. The
compiler parses the English and prints the rest.

The IR is a small part of Lean 4's core: inductive types, structures with
`extends`, functions, and propositions. So the Lean backend is close to a
printer. The IR can be stored as plain data, so ubiq can check a record
without Lean installed. The prototype keeps it in memory.

| Concept | Lean 4 | In the record | Word class | Gherkin | JSON Schema | Python |
| --- | --- | --- | --- | --- | --- | --- |
| Type | `structure`, `inductive`, `abbrev` | `types` entry | Technical noun | A noun in a step | `$defs` entry | `dataclass`, `str`, `int` |
| Field | Structure field | `properties` | Technical noun in "the X of Y" | — | Property | Attribute |
| Refinement | Subtype `{ n : Nat // 1 ≤ n }` | `minimum`, `minLength` | A limit in the definition | Argument check (C006) | Same keyword | Boundary check |
| Variant | Constructor of an `inductive` | `enum` | Adjective | Slot that takes the variant | `enum` | String |
| Inheritance | `structure B extends A` | `extends` | "A B is an A." | — | `allOf` | Subclass |
| Signature | `Stock → Item → Except Failure Stock` | `functions` entry | Technical verb and its prepositions | Step phrase | Symbol contract | `def` line |
| Body | `def … := do` | `## Procedures` | Numbered imperative steps | — | — | Function body |
| Value | `def openingStock : Stock` | `instances` entry | Name or quoted literal | Literal argument | Instance | Constant |
| Proposition | `theorem` statement | `## Rules` | "never", "does not change" | — | — | Property check |
| Example | `example : scenario1 = true` | `## Scenarios` | Given, When, Then | Scenario | — | Test |
| Type of types | `Type`, `Type 1` | The module schema | — | — | Meta-schema | — |

## Functions are values

The design starts from one idea: a function has a type made of its input and
output schemas, and an implementation is an instance of that type. Lean states
the idea exactly:

- The signature `Stock → Quantity → Item → Label → Except Failure Stock` is a type.
- `reserve` is a value of that type, as `5` is a value of `Nat`. Any implementation is a value of the signature.
- The input is a product: a tuple, or a record of named parameters. So a `params` schema is a record type.
- The function is not itself a tuple. It determines a set of input and output pairs, its graph.
- The data it returns is a value of the result type.

The graph connects the parts. A scenario lists a few points of the graph. A rule
constrains every point. A proof is a value of the rule's type, by the
Curry–Howard correspondence that the
[evidence goal](../goals/checkable-contracts-evidence-goal.md#strength-of-guarantees)
describes. The design uses three consequences of this view:

1. A function gives one output for one input. So two scenarios that do the same actions and expect different results contradict each other. The compiler reports C007 before anything runs.
2. Implementations are values of one signature type. The Lean model, the Python model, and a hand-written service are three of them, and the same scenarios run on each. In Lean, the signatures form a `class` and each implementation is an `instance`.
3. The actions of a module form one `inductive Action` type with a `run` function. A sequence of actions is a program, and the module is a state machine.

Lean can also make a result type depend on an input value. For example, a
release could require proof that the label exists. JSON Schema cannot state
that, so the design keeps such facts as rules.

## The controlled language

### Two classes of words

ASD-STE100 has about 900 approved words, and it lets an organization add its
own technical nouns and verbs. The compiler does the same:

- The closed class has about 50 grammar words. They are articles, prepositions, connectives, and the step verbs: increase, decrease, set, add, mark, find, return, fail, and stop.
- The open class is the record's declared terms. Each term has one meaning and one part of speech. Ubiq already gives each name one definition. The compiler adds the part of speech.

| Word class | What it declares | Examples |
| --- | --- | --- |
| Technical noun | A type, field, parameter, error, or instance | item, available units, opening stock |
| Technical verb | An action | reserve, release |
| Adjective | A variant | active, released |
| Literal | A value | `"widget"`, `5` |
| Article | A binding or a quantifier | "the item" names a bound value. "a reservation" means some reservation. "each" means every one. |
| Preposition | A parameter slot | "of {item}", "as {label}" |

A step phrase is the function's notation. `I reserve {quantity} units of {item}
as {label}` names the same function as `reserve s quantity item label`, as a
Smalltalk keyword message or a Lean `notation` does. The prepositions label the
parameters.

### Order

- Sentences put the subject, verb, and object in that order. A condition comes first: "If …, fail with …". This is STE procedural writing.
- Procedure steps run in their numbered order. Each step is one instruction of at most 20 words.
- A scenario is Given steps, then one or more When steps each followed by Then steps. C008 reports a step out of order.
- A rule is one sentence of at most 25 words.

### Refuse, do not guess

- Compiled sections use no pronouns, except the fixed outcomes "it succeeds" and "it fails with". Write "the item of the reservation", not "its item".
- "the X of Y" resolves by type: a field of Y's type, or a map keyed by Y's type. When both match, C010 reports it.
- A sentence that matches no pattern is an error that lists the patterns. The compiler never picks a nearest reading.
- An agent can draft sentences. Only the compiler decides whether they parse.

### STE and its dictionary

The [ASD-STE100](https://www.asd-ste100.org/) terms do not allow anyone outside
its listed groups to redistribute the dictionary. The design uses STE's
structural rules, which a linter can check, and the project's own terms, which
STE allows. A team that holds the dictionary can load it as one more lexicon.

### Why not an existing controlled language

[Attempto Controlled English](https://en.wikipedia.org/wiki/Attempto_Controlled_English)
translates a general controlled English into first-order logic. It would accept
sentences that no backend can run. GF is the right architecture and could
replace the hand-written patterns later, at the cost of one more toolchain.
[Gauge](https://docs.gauge.org/writing-specifications) and Cucumber's
[Markdown with Gherkin](https://github.com/cucumber/gherkin/blob/main/MARKDOWN_WITH_GHERKIN.md)
already run Markdown as tests, but neither types the words or generates the
code. Start with a fixed pattern list per section, and revisit GF when the
patterns stop fitting.

## The single file

### A record is a module

One record holds one module: one state type, the types it needs, its functions,
instances, rules, and scenarios. It is like one Lean file with one namespace.

A type moves to its own record when another module links to it. This is the
record-or-section rule of the [fact homes policy](../policies/fact-homes.md).
That record has the same format with no functions, so a project can keep one
type per file where it needs to.

### Fact homes in a module

| Fact | Home | Why |
| --- | --- | --- |
| Words: types, fields, errors, step phrases, signatures | Frontmatter | A schema-checked form, and decision 0003 puts contracts there |
| Values | Frontmatter `instances` | Values live in frontmatter |
| Definitions in English | A generated section | A view of the frontmatter, so prose never restates a value |
| Function bodies | `## Procedures` | Steps in the closed grammar |
| Propositions | `## Rules` | One sentence for each rule |
| Behavior | `## Scenarios` | Headings and bullet steps, as in Markdown with Gherkin |
| Rationale | `## Rationale` and other sections | Prose that the compiler does not read |

Frontmatter is the source for declarations, and English is their view. This
keeps one home for each fact. Authoring can still start in English. The grammar
works in both directions, so a later `--propose` mode can read "A reservation
is an allocation." and write the frontmatter. The prototype does not do this.

The Markdown with Gherkin parser exists only in JavaScript, and ubiq runs
scenarios with pytest-bdd ([decision 0002](../decisions/0002-gherkin-binding.md)).
So the compiler writes a plain `.feature` file from the record's scenarios.

### A JSON Schema subset is the type language

[Decision 0003](../decisions/0003-symbol-records.md) already writes contracts in
JSON Schema. The compiler accepts a subset that lowers cleanly. For everything
else, it reports which backend enforces each constraint:

| JSON Schema | Lean | Note |
| --- | --- | --- |
| `string` | `String` | `minLength` stays a JSON Schema check. The prototype says so in the Lean file. |
| `integer`, `minimum: 0` | `Nat` | |
| `integer`, `minimum: 1` or more | Subtype of `Nat` | |
| `enum` | `inductive` | |
| `object` with `properties` | `structure` | |
| `allOf` with one `$ref`, plus `properties` | `structure … extends` | Only types that nothing extends get `unevaluatedProperties: false`. A closed parent would reject its children's fields. |
| `object` with `propertyNames` and `additionalProperties` | `List (K × V)` | A map |
| `array` with `items` | `List` | |
| `pattern`, `if`/`then`, `oneOf` without a tag | Not lowered | Stays a boundary check |

## Hierarchies

- **Inheritance.** `extends` becomes Lean structure extension, a JSON Schema `allOf`, and a Python subclass. In Lean, `r.item` reaches the parent's field and `r.toAllocation` converts the value. This is not object-oriented subtyping: a function that takes an `Allocation` gets `r.toAllocation`.
- **Variants.** A sum type becomes an `inductive`. A variant that carries data needs a tagged `oneOf`, which the prototype does not support.
- **Interfaces.** A module's signatures become a Lean `class`. The reference model and each real implementation are its instances.
- **Modules.** The existing `uses` field imports another module's words. A namespace is a ubiq namespace and a Lean namespace. Registries, as in decision 0003, decide which words are public.
- **Universes.** A value has a type, and a type has the module schema as its type. Ubiq needs no more than these three levels, as the [domain model goal](../goals/domain-schema-goal.md#types-values-and-schemas) says.
- **Reachable states.** The generated `Reachable` predicate holds for the stocks that some sequence of actions makes. Theorems must quantify over reachable states. Conservation is false for an arbitrary stock with two reservations under one label. It is true for every reachable stock, because the duplicate guard prevents that stock.

## The compiler

Each stage is useful without the later ones, as the
[compiler analogy](../goals/code-records-goal.md#type-theoretic-architecture)
asks:

1. Lexicon: every word in a compiled section is declared or is a grammar word, with one part of speech.
2. Phrases: every step matches exactly one phrase, and every argument fits its type.
3. Behavior: the record's scenarios become a `.feature` file.
4. Contracts: the types become a JSON Schema bundle, and the functions become symbol records.
5. Procedures: steps become Python and Lean function bodies, the interpreted form.
6. Rules: each rule becomes a type, a theorem, a bounded check, or a property test.
7. Evidence: results return to ubiq as cited checks with their checker, version, and scope.

| Code | Reports |
| --- | --- |
| C001 | A word that is neither declared nor a grammar word, with the nearest term |
| C002 | A term used as the wrong part of speech, such as "a release" when release is a verb |
| C003 | A sentence that matches no pattern, with the pattern list |
| C004 | A step that matches no phrase, with the nearest phrase |
| C005 | A step that matches more than one phrase |
| C006 | An argument that does not fit its type, such as a quantity of 0 |
| C007 | Two expectations for the same actions that differ |
| C008 | A step out of order |
| C009 | A name or reference that does not resolve |
| C010 | A reference with more than one reading |
| C011 | An error that a procedure raises but its signature does not list, or the reverse |
| C012 | A new record that misses a required field |
| C013 | A value of the wrong type |
| C014 | A rule that should hold by type, when the type allows the value |
| C015 | A generated file or section that is stale |
| C016 | A function with no procedure, or a phrase whose slots differ from its parameters |
| C017, C018 | STE length and semicolon warnings |

Generated files follow the [fact homes policy](../policies/fact-homes.md#derived-files):
each one names its generator, the same input gives the same output, and
`--check` fails when one is stale. The generated section changes line numbers in
the record, so `--write` writes the record first and then compiles the other
outputs from it.

## What a rule becomes

| Rule shape | Example | Becomes | Strength |
| --- | --- | --- | --- |
| Bound on a value | "…are never negative" | A type: `Nat`, a subtype, or a schema minimum | Holds by construction |
| Failure frame | "When an action fails, the stock does not change." | Nothing to check. `Except` returns no new stock. | Holds by construction |
| Idempotence | "When you release the same label again…" | A theorem, and a bounded check | Formal when proved, bounded until then |
| Conservation | "…the total units of each item do not change." | A theorem for each action, and a bounded check | Same |
| Precondition | "If the quantity is more than …, fail with …" | A procedure step and its scenarios | Behavioral |

A bounded check runs every action, with arguments drawn from the record's own
literals, on every state that a few actions can reach. It is stronger than a
list of examples and weaker than a proof, and it states its depth. On a
hand-written implementation, the same rule shapes would generate property tests
for Hypothesis or fast-check.

A theorem with `sorry` is an open obligation. Ubiq can track it like an
unassessed criterion, and a proof closes it.
[leanblueprint](https://github.com/PatrickMassot/leanblueprint) does the same
for mathematics: it links informal statements to Lean declarations and builds a
dependency graph of them.

## Where this departs from recorded decisions

| Record | It says | This design | Needs |
| --- | --- | --- | --- |
| [Decision 0002](../decisions/0002-gherkin-binding.md) | Record-owned step phrases are deferred until literal phrases prove too weak. | The record owns each phrase, because the phrase is the function's notation. pytest-bdd still runs the generated `.feature` file. | A decision that supersedes that outcome |
| [Code as records](../goals/code-records-goal.md#scope) | No algorithm bodies in frontmatter. A record does not contain a programming language. | Bodies stay out of frontmatter. The procedure grammar is a small language, but it is total: no recursion, and no loop except over a finite list. | A decision on where interpreted ends and bound begins |
| [Decision 0003](../decisions/0003-symbol-records.md) | Contracts are JSON Schema. The Python signature is a view. | Kept. Lean is one more view. The compiler writes symbol records that pass the symbol schema. | Nothing |
| [Inventory example](../../examples/inventory/README.md) | There is no English-to-code compiler. | This is one, for a narrow grammar, in a separate example. | Nothing |

## Limits

- The compiler covers only what its grammar covers. Most real functions stay bound, which means hand-written. Their record still checks them through phrases, scenarios, and generated property tests.
- Each new sentence pattern needs an IR node and an emitter for each backend. That maintenance is the main cost.
- The prototype has no English morphology. Phrases are literal templates, so "1 units" parses.
- Somebody has to write the proofs. A proof of the wrong rule says nothing about the intent.
- The generated scenarios use `native_decide`, which trusts Lean's compiler. `decide` would use the kernel, at a cost in speed.
- The prototype's Lean file is not compiled yet.
- The model has state and failure, and nothing else. Time, input and output, randomness, and concurrency need declared effects, as the [typed transformations](../goals/composable-knowledge-goal.md#typed-transformations) section says.

## Plan

Each phase is useful alone and maps to records that already exist. Nothing here
becomes a criterion until a decision record promotes it.

1. **Decide.** Record three decisions: record-owned phrases (superseding part of decision 0002), the boundary of the interpreted procedure language, and the IR format.
2. **Lexicon.** Give glossary terms a part of speech, and check that compiled text uses only declared words. This is [no-code specs AC5](../goals/no-code-spec-goal.md#acceptance-evidence) (#68) and the code vocabulary question (#141).
3. **Phrases.** Store step phrases on symbol records. `ubiq check` reports unmatched steps, ambiguous steps, and arguments that do not fit, extending the checks of decision 0002.
4. **Behavior in the record.** Generate `.feature` files from record scenarios, with a freshness check. This is no-code specs AC1, AC7 (#69), and AC8.
5. **Types.** Lower the JSON Schema subset to Lean structures, with an optional CI job that builds them. This is the generated form of code as records (#142).
6. **Procedures and rules.** Rebuild the [inventory application](../../examples/inventory/README.md) from one module record, and run the generated property tests on its TypeScript service. This is no-code specs AC10 (#213).
7. **Evidence.** Record Lean results as evidence with the checker, its version, the proposition, and the outcome, following the [strength of guarantees](../goals/checkable-contracts-evidence-goal.md#strength-of-guarantees).

## Open questions

- Hand-written patterns or a GF grammar: at what point does the pattern list cost more than GF?
- Morphology: plurals and verb agreement, or literal templates only?
- Rules: a fixed catalog of rule shapes, as in the prototype, or quantified sentences as in Attempto?
- Effects: how a procedure declares input and output, time, or a call to another module.
- Lean in CI: an optional backend or a required one, given the toolchain size.
- Pronouns: allow "its" with a fixed resolution rule, or keep the ban?
- Skills: can a skill be a module, with its steps as effectful procedures? The [executable prose goal](../goals/executable-prose-goal.md#workflow-contracts) owns that question.

## Sources

- Ranta, [Grammatical Framework: a type-theoretical grammar formalism](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/09C4B3F43447ADDB0F632C64F195BC9C/S0956796803004738a.pdf/grammatical_framework.pdf), Journal of Functional Programming, 2004.
- Cucumber, [Markdown with Gherkin](https://github.com/cucumber/gherkin/blob/main/MARKDOWN_WITH_GHERKIN.md). Supported only by the JavaScript parser.
- [Gauge: writing specifications](https://docs.gauge.org/writing-specifications). Markdown specs whose bullet points are steps.
- [Attempto Controlled English](https://en.wikipedia.org/wiki/Attempto_Controlled_English) and its parser APE.
- [leanblueprint](https://github.com/PatrickMassot/leanblueprint). Informal statements linked to Lean declarations.
- [The Lean type system](https://lean-lang.org/doc/reference/latest/The-Type-System/) and [universes](https://lean-lang.org/doc/reference/latest/The-Type-System/Universes/).
- [ASD-STE100](https://www.asd-ste100.org/). Simplified Technical English, Issue 9.
