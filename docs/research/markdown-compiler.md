# Markdown as source code

Status: exploration. This document proposes a design and reports one prototype.
It adds no goal criterion. The open questions stay with the
[code-as-records exploration](../goals/code-records-goal.md#exploration), and the
first of them is the `record-owned-phrases` step of the
[code-records-decisions plan](../plans/done/code-records-decisions.md). The prototype
is the [Markdown compiler example](prototypes/markdown-compiler/README.md).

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

## Direction

A design review with the maintainer on 2026-12-03 agreed on the points below.
They are a direction, not decisions. Each point that changes a recorded
decision or policy is a step of the
[code-records-decisions plan](../plans/done/code-records-decisions.md), and its own
pull request argues it.

### Aim and position

- The aim is Markdown that a compiler with no model checks, and that generates code where the logic is small and pure. Agents can draft the English. Only the compiler decides what the English means.
- Most production code stays hand-written, and its record checks it. A module can have a generated pure core inside a thin hand-written shell that declares its effects.
- For hand-written code, ubiq complements spec-driven tools such as Spec Kit and Kiro, which put a model between the spec and the code. For generated code, ubiq runs its own pipeline with no model.

### The record

- One Markdown file holds one module. People and agents edit only its English. Ubiq writes the frontmatter of a module record from the English: a pre-commit hook writes it, and CI checks it. No bot commits.
- Declarations are in the English and in the frontmatter. Procedures, rules, and scenarios are only in the English. Generated files are read-only.
- A technical constraint, such as a regular expression, is a named rule in a small core ruleset module, as simple as the edge types. The English uses the rule by name: "A label is a slug."
- A module defines its terms in English. A term that another module uses moves to its own record. The pull request is the review.
- A grammar module is a set of pattern records. A pattern is a sentence template that expands to existing English, so it needs no change to the compiler. A module imports a grammar with a Markdown link. Patterns are private unless the registry exports them. Two patterns that match one sentence are an error (C005).
- Core has a small quantified rule form: "each", "no", and "at most one". The rule shapes of the prototype become patterns that expand into it. The form grows toward a fragment of [Attempto Controlled English](https://en.wikipedia.org/wiki/Attempto_Controlled_English), one construct at a time, when Lean and Hypothesis can both check the construct.
- Procedures are total by default. A loop is "For each …", "Repeat while …. The X decreases each time.", or "Repeat at most N times …". Running out of repeats is a declared error. A procedure that says "This procedure may not end." gives up proofs, and only tests check it.
- "The reservation's item" means "the item of the reservation", one level deep. Pronouns stay an error, except "it succeeds" and "it fails with". The `pronoun-references` step compares two ways to allow them: a pronoun written as a link to the value that it names, or the interpretation rule of Attempto.
- Mermaid diagrams of a module are generated, with a link to each record.

### Depth and evidence

- Each function has a `form`: `bound`, the default, is hand-written and checked. `interpreted` makes the procedure a reference model. `generated` makes the procedure shipped code.
- Existing code moves up these forms one function at a time. Ubiq drafts a bound record from the symbol index. Each step must pass the checks of the step before it, so the model and the old code agree before generated code replaces the old code.
- A module compiles to a signature class and a lawful class that extends it. A proof is an instance of the lawful class. A module that adds actions must prove its rules again.
- Lean is optional and runs only for modules that use it. `checks:` can cite a Lean theorem, and the Lean adapter is an optional extra.
- Hand-written code connects through one adapter for each module. The compiler generates every step definition.

### Architecture

- Ubiq core parses and checks the whole record, with [Lark](https://github.com/lark-parser/lark) and [inflect](https://pypi.org/project/inflect/). `ubiq export ir` writes the compiled form as JSON with a JSON Schema. The meaning-identity hash of the [ubiquitous meaning goal](../goals/ubiquitous-meaning-goal.md#meaning-identity) is its version.
- The generator stays in this example until the format of the compiled form is decided. Then it moves to its own repository and imports ubiq's schemas. It uses [Hypothesis](https://hypothesis.readthedocs.io/) with `hypothesis-jsonschema`, [LinkML](https://linkml.io/linkml/generators/index.html), and Lean.
- Python is the first target for generated code. TypeScript is first a target for bound code.
- Lean uses `Int`. A range is a subtype, and the guard before a "decrease" discharges its proof obligation. Profiles for the quirks of each target language come last.
- Modules are pure first and declare `effects: []`. Effects and program types, such as web, device, and service, come last.

### Assumed, not discussed

- There is no editor plugin yet. Diagnostics are JSON that agents and editors can read.
- [EARS](https://en.wikipedia.org/wiki/Easy_Approach_to_Requirements_Syntax) sentences, which Kiro uses, would be a grammar module.
- A command that turns an edit to a diagram into English is parked.

## What the prototype shows

[compile.py](prototypes/markdown-compiler/compile.py) is a throwaway
prototype. It reads one record, the
[inventory module](prototypes/markdown-compiler/inventory.md), and writes
these files with no model and no network:

| Output | Checked in this session by |
| --- | --- |
| `inventory.feature` | The official Gherkin parser (`gherkin-official`) |
| `inventory.schema.json` | The JSON Schema 2020-12 meta-schema. The record's instances validate against it. |
| `inventory.symbols.json` | Ubiq's own [symbol record schema](../../.ubiq/schemas/symbol.yaml) |
| `inventory_model.py` | All six scenarios pass on it. The rules hold for every sequence of up to three actions, which reaches 2,189 distinct stocks. |
| `Inventory.lean` | Lean 4.36.0. All six scenarios pass as `native_decide` checks. One of the three theorems is proved, and the two conservation theorems end in `sorry`. |

Each change below is a one-line edit to the Markdown. Nothing else changes.

| Edit to the record | What reports it |
| --- | --- |
| Delete "If the reservation is released, stop." | The repeat-release scenario fails. Two rules fail with a three-step counterexample. In Lean, the release proof and the repeat-release check fail. |
| The same edit, and delete the repeat-release scenario | Every remaining scenario passes. The same two rules still fail. |
| Delete the insufficient-stock guard | C011 (a declared error that no step raises), one scenario, and the schema check on a reachable stock with −1 units. Lean reaches 0 units, not −1. |
| Lower the minimum of `quantity` to 0 | C014: "The quantity of a reservation is never zero" no longer holds by type |
| Write "avalable", "After a release", or "I cancel", or expect 3 units where another scenario expects 2 | C001 with a suggestion, C002, C004 with the nearest phrase, and C007 |

The second row is the case that
[no-code specs AC10](../goals/no-code-spec-goal.md#acceptance-evidence) asks for:
a rewrite that passes every example and breaks an invariant.

### What Lean found

Lean found two problems that the Python checks alone did not show:

- **An unstated invariant.** The conservation rule needs a fact that no rule states: each label names at most one reservation. On a stock with two active reservations under one label, `release` marks both and gives back one quantity. The total units of the item go from 3 to 1. No sequence of actions makes that stock, so the bounded check never visits it. A proof by induction over `Reachable` needs the fact as a lemma, so the record should state it as a rule.
- **Two meanings of subtraction.** Lean's `Nat` subtraction stops at 0, and a Python `int` goes below 0. With the guard deleted, Python reaches −1 units, and the schema check fails. Lean reaches 0 units, and "never negative" still holds by type, because the type hides the fault. The IR must define "decrease" once: the result must stay in its type, as a precondition that the compiler checks or a theorem that it emits.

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

### Basic English

[Basic English](https://en.wikipedia.org/wiki/Basic_English) has 850 words:
600 things, 150 qualities, and 100 operations. Its only verbs are 18 operators,
such as put, get, and make. It makes other verbs from an operator and a
particle: "put together", "get up".

Basic English can lint the prose that the compiler does not read, such as
`means` entries and the Rationale. It cannot be the language of the compiled
sections:

- A compiled word is a term of the record. No general word list can say what `reserve` means. Its signature does.
- A compiled verb names one function. Basic English replaces most verbs with phrasal verbs, and STE Rule 9.3 forbids phrasal verbs because their parts do not predict their meaning.
- The step verbs (increase, decrease, set, mark, return, fail, stop) are not among its 18 verbs.

The sources disagree on who holds the copyright to its word list, so check the
terms before a tool ships the list.

### Which STE rules the compiler needs

STE has 53 writing rules in 9 sections. The compiler needs the rules that leave
one reading. Most of them hold because a sentence outside the patterns does not
parse. The other rules are style, and the compiler gives a warning or nothing.

| STE rule | In the compiler | Why |
| --- | --- | --- |
| One meaning and one part of speech for each word | Error: C001, C002 | A word names one node of the IR |
| A verb for an action, not a noun | Error: C003 | "Make a reservation" names no function. "Reserve" does. |
| No phrasal verbs | Error: C001 | "Give back" is two words for one function |
| One instruction in each sentence | Error: C003 | One step compiles to one statement |
| Condition first | Error: C003 | "If …, …" is the only conditional pattern |
| Active voice and imperative steps | Error: C003 | A step starts with its verb. The function is the actor. |
| No omitted words | Error: C003 | An omitted noun binds no value |
| Simple tenses | Error: C003 | A rule is in the present tense. The IR has no past. |
| Articles before nouns | Error: C003 | "the" binds a value, "a" means some, and "each" means every |
| Pronouns, which STE allows | Error, except "it succeeds" and "it fails with" | A pronoun needs a resolution rule. That rule is an open question. |
| Noun clusters of three words or fewer | Nothing | A declared term is one entry, whatever its length |
| 20 words for a step, 25 for a rule | Warning: C017 | Reading needs it. Parsing does not. |
| No semicolons | Warning: C018 | No pattern contains one |
| Lists for sequences | Built in | Procedures and scenarios are lists |

So the compiler needs STE's rules, but it does not need a separate rule book.
The grammar is the rule book. A parse error should name the STE rule that the
sentence breaks, so that a writer learns the rule from the error. The prototype
does not do this yet.

### Why not an existing controlled language

[Attempto Controlled English](https://en.wikipedia.org/wiki/Attempto_Controlled_English)
translates a general controlled English into first-order logic. It would accept
sentences that no backend can run. GF is the right architecture and could
replace the hand-written patterns later, at the cost of one more toolchain.
[Gauge](https://docs.gauge.org/writing-specifications) and Cucumber's
[Markdown with Gherkin](https://github.com/cucumber/gherkin/blob/main/MARKDOWN_WITH_GHERKIN.md)
already run Markdown as tests, but neither types the words or generates the
code. Start with a [Lark](https://github.com/lark-parser/lark) grammar, whose
Earley parser reports every reading of an ambiguous sentence, and revisit GF
for a second natural language.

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
| Words: types, fields, errors, step phrases, signatures | `## Definitions`, in English | Decision 0008 makes the English the only edited source |
| Values | `## Definitions`, one sentence for each instance | The same |
| Frontmatter | Derived from the English | A schema-checked form, and decision 0003 puts contracts there |
| Function bodies | `## Procedures` | Steps in the closed grammar |
| Propositions | `## Rules` | One sentence for each rule |
| Behavior | `## Scenarios` | Headings and bullet steps, as in Markdown with Gherkin |
| Rationale | `## Rationale` and other sections | Prose that the compiler does not read |

The prototype follows the [direction](#the-record): the English is the source,
and [english_source.py](prototypes/markdown-compiler/english_source.py) writes the
frontmatter from the heading, the first paragraph, and the Definitions section.
Until 2026-12-20 the prototype did the reverse, and wrote the Definitions section
from a frontmatter that people edited. The grammar now only has to parse.
Printing English from frontmatter or code helps adoption later.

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
- **Reachable states.** The generated `Reachable` predicate holds for the stocks that some sequence of actions makes. Theorems quantify over reachable states, because some rules are false for other stocks ([what Lean found](#what-lean-found)).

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
`--check` fails when one is stale. The derived frontmatter changes line numbers in
the record, so `--write` writes the frontmatter first and then compiles the other
outputs from the record.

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

The rule sentence owns the statement, and a proof file owns the proof. The
prototype reads `proofs/<theorem>.tactics` and puts it under the theorem that
the rule generates. A change to the rule or to a procedure changes the
statement, and Lean then rejects the old proof. The
[release proof](prototypes/markdown-compiler/proofs/release_again_keeps_stock.tactics)
has 25 lines and does not use `Reachable`: a second release keeps every stock.

## Targets

### Programming languages

The IR has records, sum types, a state type, failure, and total functions over
lists and maps. A target needs these, or an encoding of them.

| Target | Types | Procedures | Rules | Scenarios |
| --- | --- | --- | --- | --- |
| Lean 4 (prototype) | Structures, inductives, subtypes | Functions in `Except` | Theorems | `native_decide` checks |
| Python (prototype) | Dataclasses | Functions that raise | Bounded check | The model, and pytest-bdd for the `.feature` |
| JSON Schema (prototype) | `$defs` | — | Bounds | — |
| TypeScript | Interfaces and unions, with Zod at run time | Functions | fast-check | Cucumber-JS |
| Rust | `struct`, `enum` | Functions that return `Result` | proptest | cucumber-rs |
| Kotlin, Java, C# | Records or data classes, sealed types | Methods | jqwik, FsCheck | Cucumber-JVM, Reqnroll |
| Go | Structs. A sum type needs an interface or a tag. | Functions that return an error | rapid | godog |
| SQL DDL, Protobuf | Tables or messages | — | `CHECK` constraints | — |

Rust and Go have no structure inheritance. There, `extends` becomes an embedded
parent (Go) or a parent field (Rust). Lean does the same internally, which is
why `r.toAllocation` exists.

### Natural languages

The record's English is one concrete syntax. Another natural language needs its
own patterns and a translated lexicon: a word for each term, and a template for
each phrase whose slots can move. GF's resource grammars would supply the
morphology. Several languages can print one record, but only one of them is the
source, by the [fact homes policy](../policies/fact-homes.md).

## Adding a target or a pattern

A new target is mostly one more transpiler. A new kind of sentence is not.

| Change | Work |
| --- | --- |
| A target language | One emitter: a case for each IR node, a small runtime (map get and put), and step bindings for its test runner. The prototype's Python emitter has 86 lines. Its Lean emitter has 208, with rules and scenarios. |
| A sentence pattern with an existing meaning | One pattern, and no backend changes, as a Lean macro expands to syntax that exists |
| An IR node | One case in every emitter, and new proofs. This is the cost that grows with targets times nodes, so keep the IR small. |
| A natural language | Patterns and a translated lexicon |
| A module that adds actions to another module | A language feature, not an emitter (below) |

The front end costs more than any emitter. The prototype's lexicon, parser,
name resolution, and checks have 343 lines.

A transpiler alone does not give three things:

- **One meaning on every target.** Lean's `Nat` subtraction stops at 0, and Python's does not. The IR must define each operation once, and each emitter must keep that definition.
- **Proofs.** A proof is written against one backend's code.
- **Safe extension.** A module that adds an action to another module's `Action` type can break that module's rules, because the rules hold for every action. The new module must check them again. Type `extends` has no such problem: it adds fields, and the parent's functions still take the parent value.

## Where this departs from recorded decisions

| Record | It says | This design | Needs |
| --- | --- | --- | --- |
| [Decision 0002](../decisions/0002-gherkin-binding.md) | Record-owned step phrases are deferred until literal phrases prove too weak. | The record owns each phrase, because the phrase is the function's notation. pytest-bdd still runs the generated `.feature` file. | The `record-owned-phrases` step |
| [Code as records](../goals/code-records-goal.md#scope) | No algorithm bodies in frontmatter. A record does not contain a programming language. | Bodies stay out of frontmatter. Procedures are total by default: a loop goes over a finite list, has a decreasing measure, or has a limit on repeats. A procedure gives up proofs only when it says so. | The `function-forms` and `total-procedures` steps |
| [Fact homes policy](../policies/fact-homes.md) | Values and contracts live in frontmatter, checked by a schema binding. | In a module record, the English is the source of contracts, and ubiq writes the frontmatter as a derived section. A schema binding still checks it. | The `english-source` step |
| [Decision 0003](../decisions/0003-symbol-records.md) | Contracts are JSON Schema. The Python signature is a view. | Kept. Lean is one more view. The compiler writes symbol records that pass the symbol schema. | Nothing |
| [Inventory example](../../examples/inventory/README.md) | There is no English-to-code compiler. | This is one, for a narrow grammar, in a separate example. | Nothing |

## Limits

- The compiler covers only what its grammar covers. Most real functions stay bound, which means hand-written. Their record still checks them through phrases, scenarios, and generated property tests.
- Each new sentence pattern needs an IR node and an emitter for each backend. That maintenance is the main cost.
- The prototype has no English morphology. Phrases are literal templates, so "1 units" parses.
- Somebody has to write the proofs. A proof of the wrong rule says nothing about the intent.
- The generated scenarios use `native_decide`, which trusts Lean's compiler. `decide` would use the kernel, at a cost in speed.
- A tactic proof depends on the shape of the generated code. A change to an emitter can break a proof while the rule still holds.
- The Lean toolchain is large. The Linux archive for Lean 4.36.0 is 947 MB, and it unpacks to 3.3 GB.
- The model has state and failure, and nothing else. Time, input and output, randomness, and concurrency need declared effects, as the [typed transformations](../goals/composable-knowledge-goal.md#typed-transformations) section says.

## Plan

Three tracks can run at the same time, after the plans that are active now.
Nothing here becomes a criterion until a decision record promotes it.

- **A. Decisions, then phrases.** The steps of the [code-records-decisions plan](../plans/done/code-records-decisions.md) argue each change to a recorded decision or policy. `record-owned-phrases` comes first. Then `ubiq check` matches each scenario step to one declared phrase and generates `.feature` files: [no-code specs](../goals/no-code-spec-goal.md#acceptance-evidence) AC1, AC7 (#69), and AC8.
- **B. Words.** Give glossary terms a part of speech: no-code specs AC5 (#68) and the code vocabulary question (#141).
- **C. Prototype.** Use `Int` with range obligations, state the rule about labels, replace the bounded search with Hypothesis, and run the generated tests on the TypeScript service of the [inventory example](../../examples/inventory/README.md): no-code specs AC10 (#213).

After the `compiled-form` step, the generator moves to its own repository.
Generated Python, Lean results as evidence under the
[strength of guarantees](../goals/checkable-contracts-evidence-goal.md#strength-of-guarantees),
effects, and target profiles follow, in that order.

## What still needs work

The direction settles the questions of approach. This work remains:

1. **Arithmetic.** Lower `Int` with range subtypes, and discharge each "decrease" with its guard.
2. **Invariants.** State "each label names at most one reservation" as a rule, and prove the conservation theorems from it. A proof attempt finds such invariants, and a bounded check does not.
3. **Grammar.** Port the patterns to Lark, add the quantified rule form, and make each parse error name the STE rule that the sentence breaks.
4. **Bound functions.** Generate the adapter protocol and the step definitions, and run them on a hand-written implementation.
5. **Data.** Variants that carry data (a tagged `oneOf`), optional values, and nested maps.
6. **Modules.** Imports with `uses`, and a module that adds actions to another module.
7. **Effects.** Input and output, time, randomness, and calls to other modules. The [executable prose goal](../goals/executable-prose-goal.md#workflow-contracts) owns the question for skills.
8. **Printing.** Draft English from frontmatter or code, for adoption.

## Sources

- Ranta, [Grammatical Framework: a type-theoretical grammar formalism](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/09C4B3F43447ADDB0F632C64F195BC9C/S0956796803004738a.pdf/grammatical_framework.pdf), Journal of Functional Programming, 2004.
- Cucumber, [Markdown with Gherkin](https://github.com/cucumber/gherkin/blob/main/MARKDOWN_WITH_GHERKIN.md). Supported only by the JavaScript parser.
- [Gauge: writing specifications](https://docs.gauge.org/writing-specifications). Markdown specs whose bullet points are steps.
- [Attempto Controlled English](https://en.wikipedia.org/wiki/Attempto_Controlled_English) and its parser APE.
- [Temporal and deontic words in records](temporal-and-deontic-logic.md). Which "never", "until", and "must" sentences the current checks can decide.
- [Spec Kit](https://github.github.com/spec-kit/), [Kiro specs](https://kiro.dev/docs/specs/), and [Understanding spec-driven development](https://www.martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html) (Böckeler).
- [leanblueprint](https://github.com/PatrickMassot/leanblueprint). Informal statements linked to Lean declarations.
- [The Lean type system](https://lean-lang.org/doc/reference/latest/The-Type-System/) and [universes](https://lean-lang.org/doc/reference/latest/The-Type-System/Universes/).
- [ASD-STE100](https://www.asd-ste100.org/). Simplified Technical English, Issue 9.
- [Basic English](https://en.wikipedia.org/wiki/Basic_English) and [Britannica on Basic English](https://www.britannica.com/topic/Basic-English-artificial-language).
- [Lean 4 releases](https://release.lean-lang.org/). The source of the toolchain that compiled the prototype's output.
- [Rattle and the Markdown compiler](rattle-comparison.md). What a verified language suggests for a compiler with no required prover.
- [Rattle crate for the inventory module](prototypes/rattle-inventory/README.md). A hand-written, unchecked sketch of what a Rattle emitter could write from the same record.
