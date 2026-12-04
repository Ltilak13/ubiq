---
name: pronoun-references
question: 137
closes: false
status: proposed
decided: 2026-12-04
by: Proposed from the 2026-12-03 design review
options: [a pronoun written as a link to the value it names added by a pre-commit hook, the interpretation rule of Attempto Controlled English, keep pronouns an error]
outcome:
  - Pronouns stay an error. This record allows no new pronoun. The fixed outcomes it succeeds and it fails with stay the only exceptions.
  - A pre-commit hook does not add links to prose. One value fitting is a guess, and the compiler refuses rather than guesses.
  - If a later step allows pronouns, it follows the accessibility and agreement clauses of the Attempto interpretation rule. A pronoun resolves only when exactly one accessible antecedent remains. The most-recent tie-break of that rule is not adopted, because it picks a nearest reading.
  - The reservation's item form stays one level deep. A possessive such as its item stays an error.
---

# Keep pronouns an error

The [markdown compiler direction](../research/markdown-compiler.md#direction)
leaves pronouns an error, except the two fixed outcomes. This step compares
two ways to allow more, as the
[code-records-decisions plan](../plans/code-records-decisions.md) asks.

## Options weighed

- **A link added by a hook.** The hook would rewrite prose to add a link when
  one value fits. Choosing that value needs a judgment, so the compiler would
  guess a reading. The direction says people and agents edit only the English,
  and no bot commits, so a hook that edits prose breaks that rule.
- **The Attempto interpretation rule.** Its accessibility and agreement clauses
  are deterministic and need no model. The
  [Attempto research](https://github.com/Ltilak13/ubiq/blob/claude/next-ubiq-chunks-nfvmck-attempto-research/docs/research/attempto-controlled-english.md#anaphora-the-interpretation-rule)
  (on PR #367, not yet on main) lists them. Its resolution rule picks the most
  recent antecedent, which is the nearest reading that the direction forbids.
  Its clauses are not yet checked against APE.

## What changes

The clauses above are the candidate for a later step. The `attempto-research`
step decides which of them the grammar covers first. This record decides only
the direction: the Attempto rule with a refusal on any remaining ambiguity, and
no hook.

## What stays an error

- Every pronoun in a compiled section, except "it succeeds" and "it fails with".
- A possessive such as "its item". Write "the item of the reservation".
- A pronoun in a context that the Attempto rule excludes, such as a negated
  sentence or an if-then sentence, until a later step says otherwise.

## Not decided here

- Which Attempto clauses the grammar supports first, and how Lean or Hypothesis
  check them. That is the `attempto-research` step.
- The error code for an ambiguous pronoun.
- Pronouns in prose outside compiled sections. The compiler does not read them.
