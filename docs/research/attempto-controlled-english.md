# Attempto Controlled English and the two checkers

Status: research. This document answers one question of the
[code-records-decisions plan](../plans/done/code-records-decisions.md):
which constructs of Attempto Controlled English (ACE) can both Lean and
Hypothesis check. It proposes no decision and changes no record. The
[Markdown compiler design](markdown-compiler.md) asks for a controlled language
with a closed grammar, and ACE is the closest published example.

## Sources and limits

The ACE rules are on the Attempto site at the University of Zurich. The
pages read here are:

- [ACE 6.7 interpretation rules](https://attempto.ifi.uzh.ch/site/docs/ace_interpretationrules.html)
  (numbered in this document as I-1 to I-11 by section order on the page)
- [ACE construction rules](https://attempto.ifi.uzh.ch/site/docs/ace_constructionrules.html)
  (cited as C)
- [APE webclient help](https://attempto.ifi.uzh.ch/site/docs/ape_webclient_help.html),
  for APE's outputs and error reporting

The interpretation page states it covers ACE 6.7. Rules changed across
versions, so the version matters.

For the checkers:

- [Lean reference, tactic proofs](https://lean-lang.org/doc/reference/latest/Tactic-Proofs/Tactic-Reference/),
  read only as far as the opening of the `decide` section. The rest of that
  section was not read.
- [Hypothesis strategies reference](https://hypothesis.readthedocs.io/en/latest/reference/strategies.html)
- [Hypothesis home page](https://hypothesis.readthedocs.io/en/latest/)

Not verified:

- The ACE manual (Fuchs, Schwertel, Schwitter 1999) and the ACE 4 grammar
  report (Hoefler 2004) were found by search only. I did not read their
  text, so nothing below cites them.
- The ACE modal semantics. The interpretation page has no modal rules. The
  only modal semantics I found are DRS slides from 2006 (a search excerpt),
  which I did not read in full.
- Negation as failure. No rule in the pages read gives its meaning.
- Mathlib's instance for a `∀` over a `Fintype`. A Zulip thread names
  `Fintype.decidableForallFintype`. I did not confirm it in Mathlib's docs.
- Whether APE's code follows every rule on the page. The pages describe the
  rules, not the implementation.

## Two ideas to keep apart

ACE is checked in two ways here, and neither is a model:

- A Lean proposition over a finite model. Each ACE sentence becomes a
  proposition about a finite type, such as `Fin n` or a small structure with
  a `Fintype` instance. `decide` then evaluates it. The check is total: for a
  finite domain, the answer is yes or no.
- A Hypothesis property. The same sentence becomes an assertion that
  Hypothesis tests on generated inputs. The strategies reference says these
  inputs are generated and shrunk on failure. It does not say they are
  exhaustive, and Hypothesis does not prove a property. Its home page says it
  will "randomly choose which of those inputs to check".

So a construct "maps" to Lean when the finite-model proposition is decidable,
and to Hypothesis when a generator can produce cases that exercise it. For a
small finite domain, Hypothesis can also enumerate all values with a sampled
collection, but that is a test of the finite cases, not a proof.

## Construct table

The table covers the constructs the plan names. "Lean" and "Hypothesis" say
whether each maps, with the reason.

| Construct | Source | Lean (finite model) | Hypothesis | Reason |
| --- | --- | --- | --- | --- |
| `a` / `some` (existential) | I-6.1 | Yes | Yes | `a` means existential quantification, so it is `∃ x : α, P x` over a finite type. |
| `every` / `all` | I-6.3, I-6.4 | Yes | Yes | Universal over a finite type, equivalent to an if-then sentence by I-6.4, so one translation serves both. |
| `each` / `no` / `at most one` | C, I-6.2 | Yes | Yes | Already in scope. Named in the plan as the starting set. |
| `does not` / `is not` (verb phrase negation) | C | Yes | Yes | Negation of a decidable predicate is decidable. The construction rule names it, but no scope rule is given. |
| `it is false that` / `it is not true that` | C | Yes | Yes | Sentence-level negation, the same as `¬` on the whole proposition. |
| `it is not provable that` (negation as failure) | C | Not verified | Not verified | The pages give no meaning. A finite model has no provability predicate without a separate definition. |
| `if ... then ...` | C, I-5.2, I-6.4 | Yes | Yes | Implication between decidable propositions. I-5.2 says the scope of the then-part runs to the end of the coordination. |
| Relative clause on a noun (`that`, `who`) | C, I-4.1 | Yes | Yes | I-4.1 says the clause modifies the immediately preceding noun, so it is a conjunction of the noun's predicate with the clause's predicate. |
| `and` / `or`, with `,and` / `,or` | C, I-4.2 | Yes | Yes | Binding order is given: `and` > `or` > `,and` > `,or`. A parser must encode it, and the Lean and Hypothesis forms must match it. |
| `that`-clause (sentence subordination) | I-5.1 | Yes, after parsing | Yes, after parsing | Scope runs to the end of the simple sentence. Decidable once scope is fixed. |
| Passive (`A card is entered by John`) | I-9.1, I-9.2 | Yes | Yes | I-9.1 says a passive means the same as its active counterpart, so it rewrites to the active form. A `by` agent is required (I-9.2). |
| Surface-order quantifier scope | I-6.2 | Yes | Yes | Scope follows text position. The page has no general surface-order rule, so each quantifier's scope is taken from I-6.2 and I-6.3 only. |
| Plural, collective (`two girls`) | I-1.1, I-1.2 | Not first | Not first | A group reading needs set-valued semantics. Lean can state it with `Finset`, but the rule is not simple enough for a first fragment. |
| Plural, distributive (`each of two girls`) | I-1.3 | Yes | Yes | Each member is checked on its own, so it reduces to a `∀` over the members. |
| Pronouns (`he`, `she`, `it`, `they`) | I-8.8 | See below | See below | Depends on the anaphora rule. See the section below. |
| Reflexive pronouns (`herself`, `her own`) | I-8.9 | See below | See below | Resolves to the sentence subject if gender and number agree. |
| Definite noun phrase (`the card`) | I-8.10, I-8.11 | See below | See below | Resolves to the most recent accessible matching noun phrase, or introduces a new entity if none exists. |
| Modality (`can`, `must`, `may`, `should`) | C, I-8.4 | Not verified | Not verified | The construction page lists the modals. The interpretation page has no modal rules, only an accessibility block. |
| Countable vs mass nouns, hyphenation | I-7.1, I-7.2 | Not relevant | Not relevant | Lexical choices, not logic. |
| Arithmetic expressions, strings | I-10, I-11 | Not relevant | Not relevant | APE does not evaluate them (I-10.3, I-11.2). |

## Recommended first fragment

Beyond `each`, `no`, and `at most one`, the first fragment should be:

1. `a` and `some` as existential quantifiers (I-6.1).
2. `every` as a universal quantifier, with the if-then equivalence of I-6.4
   tested as a property. This checks the translation rule itself.
3. `does not` and `is not` in verb phrases.
4. `if ... then ...`, with the then-part scope of I-5.2.
5. Relative clauses on a noun (I-4.1), with a fixed `and` and `or` order
   (I-4.2).

Leave out for now: plurals, modality, negation as failure, and anaphora.
Plurals need a set semantics, modality has no rules on the page, and
anaphora is the subject of the next step.

For each fragment construct, the test is:

- Lean: a proposition over `Fin n` or a small structure with a `Fintype`
  instance, closed by `decide`.
- Hypothesis: a generator for the finite domain, asserting the same
  proposition.

Both should agree on every case. Agreement on a finite domain is the check.
Hypothesis adds nothing on a finite type that `decide` does not already
settle, so its value is for the translation (parser and rule order), where
generated sentences exercise the rules.

## Anaphora: the interpretation rule

This section is for the [pronoun-references](../plans/done/code-records-decisions.md)
step, which asks whether a pronoun can be a link to the value it names, or
whether ACE's interpretation rule works better. The rules below are from the
[interpretation page](https://attempto.ifi.uzh.ch/site/docs/ace_interpretationrules.html),
section 8.

Accessibility (I-8.2 to I-8.7):

- Antecedents are governed by accessibility, recency, specificity, and
  reflexivity.
- Proper names are always accessible, and repeating a name is also an anaphor
  (I-8.3).
- A non-name antecedent is not accessible in a negated sentence, a sentence
  with a modal auxiliary, a subordinate clause, a question, or a command
  (I-8.4). The page's examples: `John does not enter a card. *It is correct.`
  and `John can enter a card. *It is correct.`
- A non-name antecedent is not accessible in a universal or if-then sentence
  (I-8.5).
- An antecedent in the if-part is accessible in the then-part (I-8.6).
- An antecedent in a disjunction is accessible only in later disjuncts (I-8.7).

Resolution (I-8.8 to I-8.13):

- Non-reflexive pronouns (`he`, `she`, `it`, `they`) resolve to the most
  recent accessible noun phrase that agrees in gender and number, and that is
  not the subject of the pronoun's own verb phrase (I-8.8). `they` can refer
  to a noun phrase conjunction.
- Reflexive pronouns (`herself`, `her own`) resolve to the sentence subject,
  if it agrees in gender and number (I-8.9).
- A definite noun phrase resolves to the most recent and most specific
  accessible noun phrase that agrees in gender and number (I-8.10). If none
  exists, it is treated as indefinite and introduces a new entity (I-8.11).
- Numbers, expressions, lists, sets, and strings cannot be referred to
  anaphorically (I-8.1).
- Capitalised words not in the lexicon are singular proper names of undefined
  gender, and a later pronoun fixes the gender (I-8.13).

What this means for the two options:

- ACE's rule is deterministic. It needs the sentence structure, the
  accessibility scope, and the agreement features, and no model. A checker
  can run the same rule, and the output is either one antecedent or an error.
  This matches the plan's requirement that the record check itself.
- A "link to the value it names, added when one value fits" is a different
  rule. It can pick a value that the ACE rule would reject, such as a subject
  that is excluded by I-8.8, or an antecedent under negation (I-8.4). It
  also needs a model to decide that one value fits. The ACE rule needs none.
- In a finite-model check, the resolved pronoun becomes a bound variable of the
  antecedent's quantifier. Lean can check that by `decide`. Hypothesis can
  test that the resolution follows the rule over generated sentences.

Not verified: whether APE implements every clause above exactly. The APE help
page describes outputs and errors, not the resolution algorithm, and I did
not read the APE source.
