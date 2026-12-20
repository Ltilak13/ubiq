---
name: logic-parity
question: 986
status: proposed
accept_on_merge: true
decided: 2026-12-19
by: proposed in a Claude Code session on 2026-12-19, for step logic-parity of plan logic-parity
built: false
options: [no parity work, print a formula of each rule, full Attempto Controlled English, grow a parity table one construct at a time, logical symbols as the source]
outcome:
  - "The controlled English of a record can express each construct of first-order logic in the parity table of this record. Each English form has one meaning, and Lean, Python, Gherkin, and JSON Schema keep that meaning."
  - "Ubiq never shows logical notation. The English is the only surface that people and agents read and write. No formula is in the record, in the generated Gherkin, or in a derived view."
  - "A construct joins the grammar only when Lean and Hypothesis can both check it, as decision 0012 says. The table marks each row as in the grammar today, added by this decision, or later."
  - "Scope follows word order. The grammar refuses a sentence whose scope it cannot fix, with a diagnostic. It never picks a reading."
  - "In the generated .feature file, each rule is a Rule block whose title is the rule's English sentence. An @invariant tag on a Rule says that its Then steps hold after every action of every run. The bounded check, and Lean when a module uses it, decides that. The Examples under the Rule are examples, not the proof."
  - "The quantifier and connective words in steps are declared phrases with one meaning (decisions 0007 and 0012). A step definition cannot read them its own way."
---

# Give the controlled English the reach of first-order logic

## The question

A module record states its rules in controlled English
([decision 0008](0008-english-source.md)). The compiler reads each sentence into one typed
tree and writes Lean, Python, Gherkin, and JSON Schema from it
([markdown compiler research](../research/markdown-compiler.md#one-model-several-notations)).
Today the grammar reads a few fixed rule shapes. An author who needs "some", "or", or a nested
quantifier has no sentence for it.

Can the controlled English express each construct of first-order logic, with one meaning that
every target keeps, without showing logical notation to readers?

## Options

- **No parity work.** The grammar keeps its fixed rule shapes. Each new rule that needs a new
  construct needs a new shape, and two shapes can give one word two meanings.
- **Print a formula of each rule.** An earlier draft of this record chose it: the compiler
  printed a first-order formula next to each rule, so that a reader could check the reading.
  The owner dropped it. The aim is parity, not display. A formula is a second surface that a
  reader must learn, and the English must carry the meaning alone.
- **Full Attempto Controlled English.** Rejected. ACE accepts sentences that no backend can run
  ([why not an existing controlled language](../research/markdown-compiler.md#why-not-an-existing-controlled-language)).
- **Grow a parity table one construct at a time.** A construct joins when Lean and Hypothesis
  can both check it. This is the outcome. The
  [Attempto research](../research/attempto-controlled-english.md#recommended-first-fragment)
  recommends this order, and [decision 0012](0012-grammar-modules.md) set the rule.
- **Logical symbols as the source.** Rejected by [decision 0008](0008-english-source.md): two
  sources of one rule can disagree.

## The parity table

The meanings come from the ACE 6.7 interpretation rules, numbered as in the
[Attempto research](../research/attempto-controlled-english.md#construct-table). Lean checks
each row as a proposition over a finite model with `decide`. Hypothesis checks the same
sentence on generated models. "Today" means the fixed rule shapes and conditions of the
[prototype compiler](../research/prototypes/markdown-compiler/README.md). "Adds" means this
decision adds the general form.

| Logic | English form | Meaning | Checkers | Status |
| --- | --- | --- | --- | --- |
| For all | "every", "each" (I-6.3) | True for each value of the noun's type that fits the relative clause | Lean `decide`, Hypothesis | Today in one shape ("of each item"); adds the general form |
| There is | "a", "an", "some" (I-6.1) | True for at least one value | Lean, Hypothesis | Today in one condition ("a reservation has the label"); adds the general form |
| Not | "no" | No value fits | Lean, Hypothesis | Adds (decision 0012 names it) |
| Not | "does not", "is not" | The verb phrase is false | Lean, Hypothesis | Today in "does not change" and "is not in"; adds the general form |
| Not | "never" | In a rule, false in each state the rule covers | Bounded check, Lean | Today in "is never negative" and "is never zero"; time words stay later |
| And | "and" | Both parts are true | Lean, Hypothesis | Adds |
| Or | "or" | At least one part is true | Lean, Hypothesis | Today in lists of actions; adds the general form |
| Binding order | "and", "or", ", and", ", or" (I-4.2) | "and" binds before "or", "or" before ", and", ", and" before ", or" | Lean, Hypothesis | Adds |
| If, then | "If …, then …" (I-5.2) | The then-part holds when the if-part holds. It runs to the end of the sentence. | Lean, Hypothesis | Today as "When …," in fixed shapes; adds the general form |
| For all, as if-then | "every X is Y" means "If there is an X, then the X is Y" (I-6.4) | One meaning, two sentences | Lean, Hypothesis | Adds, as a tested equivalence |
| Counting | "at most one", "exactly one" | The number of values that fit is at most one, or exactly one | Lean, Hypothesis | Adds (decision 0012 names "at most one") |
| Equals | "is" between two values | The two values are equal | Lean, Hypothesis | Today for a status; adds the general form |
| Relation between terms | "the X of Y" | The field or the map entry of Y. C010 refuses a phrase that can mean both. | Lean, Hypothesis | Today |
| Relative clause | "that", "who" (I-4.1) | The noun's type and the clause are both true | Lean, Hypothesis | Adds |
| Scope | Word order (I-6.2) | A quantifier earlier in the sentence contains a later one. "Every reservation holds an item" and "A reservation holds every item" have different meanings. | Lean, Hypothesis | Adds |
| Unfixable scope | A sentence that word order does not settle | Refused with a diagnostic | The compiler | Adds |

The grammar refuses a sentence whose scope it cannot fix, as the markdown compiler research
says ([refuse, do not guess](../research/markdown-compiler.md#refuse-do-not-guess)). Two
examples: a definite noun phrase such as "the reservation" that two quantifiers could bind, and
a relative clause followed by a bare "and", which can continue the clause or the sentence. The
diagnostic names the words and asks for a sentence that fixes the scope, such as "and that".

A bare "a" means "there is" (I-6.1). The prototype's rule shape "The available units of an
item are never negative" reads "an" as "each". It stays a fixed pattern that expands to "each",
as [decision 0012](0012-grammar-modules.md) says of rule shapes. It is not the general form.

## How parity shows in Gherkin

A reader sees a rule in two places: its sentence in the record, and its `Rule:` block in the
generated `.feature` file. In that file:

- Each rule is a `Rule:` block. Its title is the rule's English sentence.
- An `@invariant` tag on a `Rule:` says that its Then steps hold after every action of every
  run. The bounded check decides that, and Lean when a module uses it. The Examples under the
  rule are examples, not the proof.
- The quantifier and connective words in steps, "each", "every", "some", "no", "not", "at most
  one", "and", "or", and "If …, then …", are declared phrases with one meaning
  ([decision 0007](0007-record-owned-phrases.md), [decision 0012](0012-grammar-modules.md)). A
  step definition does not read them as free text. The step binding of
  [decision 0002](0002-gherkin-binding.md) resolves a step by its phrases.
- Scope follows word order, in a step as in a rule, and a step whose scope cannot be fixed is
  refused.

## What this does not settle

- Time and duty words. "Eventually", "until", "must", and "may" are later. The
  [temporal and deontic research](../research/temporal-and-deontic-logic.md) asks which of them
  a check can decide.
- Plurals as groups, such as "two reservations hold the item together". They need a set
  meaning ([Attempto research](../research/attempto-controlled-english.md#construct-table)).
- Modality, such as "can" and "should". The ACE pages give it no rules.
- Pronouns. They stay an error ([decision 0013](0013-pronoun-references.md)). Where ACE writes
  "it", the grammar writes the noun again, as in "the reservation".
- Tags on `Rule:`. The Gherkin version that ubiq pins must be checked for a tag on a `Rule:`
  block before the compiler writes one. The prototype's test parses its output with the
  installed parser, but that is not the lower end of the pin.
- The grammar itself. This decision fixes the meanings. The `logic-parity-grammar` step of
  [plan logic-parity](../plans/logic-parity.md) adds the constructs to the Lark grammar.

## Relation to other work

The [Rattle comparison](../research/rattle-comparison.md#logic-notation) maps a rule's English
to `→`, `∀`, `¬`, and `∃` to explain what each check decides. That table is research for
maintainers. This decision keeps such symbols out of records and out of generated files.
