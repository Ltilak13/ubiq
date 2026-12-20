---
name: identifier-vocabulary
question: 141
status: accepted
decided: 2026-12-05
by: Lucas accepted it in the 2026-12-05 design review
built: false
options: [derive each identifier from its term by one fixed rule, name each identifier by hand, check only public names, check every identifier word, lint identifiers with the Vale export]
outcome:
  - An identifier is its term with each space replaced by an underscore. The spelling and case of the term stay as written, so `load goal` is `load_goal`, `PlanError` is `PlanError`, and `BLOCKED BEGIN` is `BLOCKED_BEGIN`. A dotted member is its parent's identifier, a dot, and its own term, so `GitHub snapshot` is `GitHub.snapshot`.
  - A term with a character other than a letter, a digit, or a space, or one that starts with a digit, names no symbol.
  - The identifier keeps the word order of its term. A function term should start with its verb, as the STE rule for action terms asks. The identifier check does not enforce this order.
  - The mapping adds no prefix or suffix. A term carries an affix only when the affix is part of its meaning, such as `cmd` in `cmd sync` or `Error` in `PlanError`. A leading underscore marks a private name and is never part of a term.
  - Only public names are checked against the vocabulary. A public name has a symbol ID under [decision 0003](0003-symbol-records.md). Each word of a public identifier must occur in an approved term. Private names are not checked.
  - An alias is a prose spelling. An identifier is never made from an alias, and a symbol whose term is an alias is reported with its canonical term.
  - The Vale export (#68) lints prose only. It does not read code, and its `use_instead` rules do not apply to identifiers, because an identifier is derived, not written.
  - The identifier check reports an error when a public symbol's name differs from the identifier its term gives. It reports one summary warning, with a count and the list of words, for the public words that no approved term contains, and a warning for each alias term. The error and warning codes are set by the implementation step.
---

# Derive identifiers from terms

The [markdown compiler direction](../research/markdown-compiler.md#direction)
puts one term on each symbol, so one vocabulary names the records, the prose,
and the code. The [controlled language section](../research/markdown-compiler.md#two-classes-of-words)
gives each term one meaning and one part of speech. This record decides how a
term becomes an identifier, as the `identifier-vocabulary` step of the
[code-records-decisions plan](../plans/done/code-records-decisions.md) asks.

## The rule already holds

The symbol records under `src/ubiq/*.md` already follow this rule. Applying it
to each `term` gives the name of its symbol, in all 52 entries, with no
mismatch. Examples: `load goal` gives `load_goal`, `cmd sync` gives `cmd_sync`,
`GitHub pulls` gives `GitHub.pulls`, and `PlanError` gives `PlanError`. The
rule is therefore a check of existing practice, not a new naming scheme.

The word check is different. Of the 58 distinct words in those names, 57 are
not in any of the 18 [glossary records](../../glossary). A rule that makes every
word an error would fail on the current code. The check reports the words in one
summary warning until the vocabulary covers them.

## What stays

- [Decision 0003](0003-symbol-records.md) still holds. A public symbol's ID is
  `symbol:` followed by its name, and the name is checked against the term.
- Prose is written with the canonical term. Vale and the glossary keep their
  own rules.

## Not decided here

- The error and warning codes, and the name of the check. The implementation
  step sets them.
- The part-of-speech field and the `approved` field of a word record. Those
  belong to [#68](https://github.com/Ltilak13/ubiq/issues/68).
- Names outside Python, such as the shell scripts that [#151](https://github.com/Ltilak13/ubiq/issues/151) covers.
- Whether the vocabulary grows to cover the words of the sync and plan
  modules. That is glossary work, and the warnings show what is missing.
