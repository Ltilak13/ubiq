---
name: evidence-citations
question: 73
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-17
by: proposed in a Claude Code session on 2026-12-17, for step evidence-citations of plan checked-evidence
built: false
options: [keep checks for pytest node ids and describe formal checks in prose, extend checks with a prefixed citation for each checker, add a separate evidence field with typed entries]
outcome:
  - "A record cites a formal check in `checks:` as `CHECKER:PATH#NAME`, such as `tla:specs/claim.tla#NoDoubleClaim`. An entry without a prefix stays a pytest node id."
  - "The checkers are `tla` (a TLA+ model), `kani` (a Kani harness in Rust), `lean` (a Lean theorem), and `bend` (a Bend law). Each new checker is one entry in one table in the code."
  - "`ubiq check` reports E020 when the cited file does not exist or defines nothing of that name. It reads the file as text and runs no checker."
  - "Each kind of citation has one strength: `tla` is `model`, `kani` is `bounded`, `lean` and `bend` are `proof`, and a pytest node id is `example`. The proof text names the strength of each citation, and strengths are listed, never merged into one."
  - "Ubiq runs no checker. A result for a formal citation arrives in the results file, as a test result does, and a citation with no result withholds the pass."
---

# Cite a formal check the way a record cites a test

A record proves itself with the tests it cites in `checks:`
([cited tests](../github-sync.md#cited-tests)). `ubiq check` reports E020 for a cited test
that does not exist, so a renamed test cannot silently withhold a proof. A model check or a
proof has no such citation. A record can describe one in prose, and nothing fails when the
model, the harness, or the law is deleted.

The [checkable contracts and evidence goal](../goals/checkable-contracts-evidence-goal.md#strength-of-guarantees)
asks that different kinds of checks stay distinguishable and that a claim be connected to
its contract, checker, and result. This decision is the smallest step toward that: one
citation form, an existence check, and a named strength.

`question` is #73, the issue of criterion AC1 of that goal, which asks that checks of
different kinds be told apart. `closes` is false: the issue is closed as not planned, and
this decision settles a part of the criterion, not all of it.

## Options

Keeping `checks:` for tests only leaves formal checks in prose. Tools that pair an agent
with a model checker work this way: a skill file lists the code each check covers and the
commit it was last confirmed at, and an agent is asked to keep the list current. Nothing
fails when the agent forgets.

A separate `evidence:` field with typed entries says more, but it splits one question,
"is this record proved", across two fields. Every record schema that has `checks:` would
gain a second field, and [proof.py](../../src/ubiq/proof.py) would judge two lists.

A prefix in `checks:` reuses what exists: the one place that judges a record, the results
file, and E020. A record that cites a test and a model lists both, and both must pass.

## What the existence check reads

The check is textual and per checker, so `ubiq check` needs no checker installed:

| Checker | `PATH` | `NAME` is found as |
| --- | --- | --- |
| `tla` | a `.tla` file | an operator defined at the start of a line, `NAME ==` |
| `kani` | a `.rs` file | a function `fn NAME` that follows `#[kani::proof]` or `#[kani::proof_for_contract(...)]` |
| `lean` | a `.lean` file | a declaration `theorem NAME` or `lemma NAME` |
| `bend` | a `.bend` file | a definition `def NAME` at the start of a line |

A deleted law is the case this catches. A proof language can pass its own check after a law
and its proof are removed together, because nothing outside the proof file names the law. A
record that cites the law does name it.

## Strength

The strength says what a pass establishes within its scope. It is a label, not a rank that
ubiq compares or sums:

- `example`: the cases a test wrote down passed.
- `model`: every order of steps in a bounded model of the design satisfied the rule.
- `bounded`: every input up to a stated bound satisfied the rule, on the real code.
- `proof`: a checker accepted a proof of the stated proposition.

A property test on generated inputs is a pytest node id and so reads `example` under this
decision. Telling it apart as `sampled` is an open point.

## Open points

- Drift is not decided here. A later decision says how a citation names the code it covers
  and the commit it was last confirmed at, and what `ubiq check` reports when that code
  changes ([criterion AC4](../goals/checkable-contracts-evidence-goal.md#acceptance-evidence)).
- How a result for a formal citation gets into the results file is left to the step that
  builds the first model. The key is the citation as written.
- Whether a property test gets its own strength, and whether ubiq finds it by a marker or by
  reading the test.
- A record of the seeded break that a check was seen to catch has no field yet.
