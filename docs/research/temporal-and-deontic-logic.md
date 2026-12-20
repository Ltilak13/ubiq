# Temporal and deontic words in records

Status: research. This document asks which words about time ("never",
"until", "eventually") and which words about duty ("must", "never", "may")
in ubiq's records and agent instructions a check with no model can decide. It
proposes no decision and changes no record. The
[Markdown compiler design](markdown-compiler.md) turns each rule sentence into
a type, a theorem, a bounded check, or a property test. The
[Attempto note](attempto-controlled-english.md) chose the first quantifier
fragment with a two-checker test. This note applies the same test to temporal
and deontic words.

## Sources and limits

Primary sources read:

- Stanford Encyclopedia of Philosophy (SEP),
  [Temporal Logic](https://plato.stanford.edu/entries/logic-temporal/).
  I read the operator definitions in sections 3.1, 4.1, and 4.2, the
  decidability remark in 4.3, and the safety, liveness, and fairness patterns
  in 11.1. I read the page through a fetch tool that summarizes, so I checked
  the quotes below against its output, not against the page source.
- SEP, [Deontic Logic](https://plato.stanford.edu/entries/logic-deontic/).
  I read sections 1.2 (the definitional scheme), 2.1 (the axioms of Standard
  Deontic Logic), 4.1 and 4.2 (Chisholm's puzzle), and the part of 5.3 on
  obligation and future time. The rest of the page was not read.
- Alpern and Schneider,
  [Defining Liveness](https://www.cs.cornell.edu/fbs/publications/defliveness.pdf),
  Information Processing Letters 21 (1985) 181–185. I read sections 1 to 3
  from the text of the PDF.
- Hypothesis, [Stateful tests](https://hypothesis.readthedocs.io/en/latest/stateful.html),
  for `RuleBasedStateMachine`, `@rule`, `@invariant`, and `@precondition`.
- Rattle README at
  [commit 3237c14, line 84](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/README.md#L84),
  read from a local clone at that commit.
- This repository at commit `bdaf60c`: [AGENTS.md](../../AGENTS.md), the five
  skills under `skills/`, the two files under `docs/policies/`, and the
  records under `docs/goals`, `docs/plans`, `docs/decisions`, and
  `docs/features`.

Not verified:

- Pnueli's 1977 paper that introduced temporal logic for programs, and
  Lamport's 1977 paper that first named safety and liveness. Alpern and
  Schneider cite the second as their reference [2]. I read neither, so nothing
  below cites them directly.
- The SEP temporal page gives no complexity for LTL model checking in the
  parts I read. Nothing below states one.
- The ACE modal semantics. As the Attempto note's "Not verified" list says,
  the ACE interpretation page has no modal rules. I did not look for them
  again.
- That `decide` can enumerate every action sequence of a fixed length in Lean
  in usable time. I did not run it. The Attempto note also did not confirm the
  Mathlib instance that makes a `∀` over a finite type decidable.
- The word counts below come from `grep`. A count can include a word in a code
  span or a quoted example. I read each occurrence in the deontic sample, but
  not each occurrence in the temporal counts.

## Two kinds of property

Alpern and Schneider give the split that this note uses. An execution is an
infinite sequence of states, and a property is a set of executions:

- A safety property "stipulates that some 'bad thing' does not happen during
  execution". If it fails, "there is an identifiable point at which this can
  be recognized": some finite prefix already violates it, whatever comes next.
- A liveness property "stipulates that a 'good thing' happens during
  execution". For liveness, "no partial execution is irremediable: it always
  remains possible for the required 'good thing' to occur in the future".
- "Every property is shown to be the intersection of a safety property and a
  liveness property."
- "A proof that a program satisfies a safety property rests on an invariance
  argument, while a proof that a program satisfies a liveness property depends
  on a well-foundedness argument."

The SEP temporal page gives the patterns in LTL (section 11.1). Safety has the
forms `G p`, `q → G p`, and `G(q → G p)`. Liveness has `F p`, `q → F p`, and
`G(q → F p)`. Fairness has `GF p` and `FG p`. `G` is "always" (`□`), `F` is
"eventually" (`◇`), and `F φ` is `⊤ U φ` (section 4.2).

The consequence for ubiq: every check that ubiq runs sees a finite thing. A
type sees one value, a bounded check sees runs of a fixed depth, and CI sees
the history of `main` so far. A finite observation can refute a safety
property. By the definition above, no finite observation can refute a
liveness property.

## Temporal words in records

Counts are whole-word, case-insensitive `grep` matches across the 83 files
under `docs/goals`, `docs/plans`, `docs/decisions`, and `docs/features`.

| Word | Count | LTL shape | Class |
| --- | --- | --- | --- |
| never | 65 | `G ¬p` | Safety |
| always | 13 | `G p` | Safety |
| does not change | 11 | `G(x = x₀)` over an action | Safety |
| at most once | 4 | `G(p → X G ¬p)` | Safety |
| before | 117 | `¬q W p`: no `q` before `p` | Safety, when it orders two events |
| after | 110 | Usually step order, as `before` | Safety, when it orders two events |
| within | 16 | `G(q → F≤k p)`, a bounded response | Safety, when `k` is a count |
| until | 69 | `p W q` or `p U q` | Weak until is safety. Strong until adds `F q`, which is liveness. |
| eventually | 0 | `F p` | Liveness |

The record that uses "until" most shows the difference. The goal records say an
assessment "stays partial until the owner records a review". Read as weak until
(`partial W review`), that is safety: it fails only if the assessment leaves
`partial` before a review exists, and a check on one commit can see that. Read
as strong until, it also says that the review happens. No check can refute
that part, because the review can always still come. AC10 of the
[work-tracking goal](../goals/work-tracking-goal.md) has the same form: the
sync names the plan "until the `record-prs` job writes its `done`".

"Within" is safety only when its bound is a count of steps or runs. A bounded
response, "within `k` steps after `q`, `p`", fails at a finite point: step
`k` after a `q` with no `p`. This follows from the Alpern and Schneider
definition. An unbounded "eventually" has no such point.

## What each check can decide

| Check | Safety (`□`) | Liveness (`◇`) |
| --- | --- | --- |
| Type | Decides a state invariant that the type can hold, such as "never negative" as `Nat`. It cannot state a property of a sequence. | Cannot state it. |
| Bounded check | Refutes a violation within its depth. It does not show the property past that depth. | Cannot refute it, because no finite prefix is irremediable. It can decide a bounded response, which is safety. |
| Hypothesis property test, stateful | An `@invariant` runs "after every step" of a generated run, so it can refute safety on the runs it generates. It does not enumerate all runs. | Cannot refute it, for the same reason. |
| Lean, optional | Can prove `G p` over `Reachable` by induction, the "invariance argument". The prototype has two conservation theorems over `Reachable`, and both end in `sorry`. | Needs a well-foundedness argument, such as a variant that decreases. Possible in Lean, but the prototype generates nothing for it. |

Rattle has the same gap. Its README lists, under open questions, "Proving
liveness and constant time: We can prove termination but can't show liveness
or security properties around timing or side channels"
([README line 84](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/README.md#L84)).
So a Rattle backend would not close this gap for ubiq today.

Result: every safety word in the table maps to the current checks. "Never",
"always", "does not change", and "at most once" map now. "Before", "after",
"until", and "within" map once the parser fixes which event is which. Unbounded
"eventually" and strong "until" do not map. A record that needs them should say
"within" with a bound, or keep the liveness part as a judgment that a reviewer
signs.

## Deontic words in agent instructions

### Sample and method

The sample is the agent instructions that are records or policy: AGENTS.md, the
five files `skills/*/SKILL.md`, and the two files under `docs/policies/`. That
is 705 lines. Skill references under `skills/references/` and the guides under
`docs/agents/` are not in the sample.

Method: a whole-word, case-insensitive `grep` for `must`, `should`, `may`,
`never`, `always`, `do not`, `don't`, and `can't`. I read each match in its
sentence and classed it. "Only" (33 matches) restricts scope in most sentences
and is not classed here.

| Word | Matches |
| --- | --- |
| must | 6 |
| never | 9 |
| should | 0 |
| may | 2 |
| always | 0 |
| do not | 18 |
| don't | 5 |
| can't | 2 |
| Total | 42 |

The instructions use "should" nowhere in the sample, and "may" twice. The
common form is an imperative prohibition: "Never…" or "Do not…".

### Classes

Of the 42 matches, 13 describe a fact and impose no duty. Examples: "It never
rewrites docs" ([apply-ubiq](../../skills/apply-ubiq/SKILL.md)), "GitHub and
Obsidian don't open it" (AGENTS.md), and "The repository's own instructions may
limit new goals" ([track-work](../../skills/track-work/SKILL.md)), where "may"
is possibility, not permission.

The other 29 are deontic. In the scheme of SEP section 1.2, with `OB` the
obligation operator, impermissible is `IM p := OB ¬p` and permissible is
`PE p := ¬OB ¬p`:

- Obligation (`OB p`): 6, all "must". Three are in
  [compose-ubiq](../../skills/compose-ubiq/SKILL.md) and three are in the
  [goal evidence policy](../policies/goal-evidence.md).
- Prohibition (`IM p`): 22, all "never", "do not", or "don't".
- Permission (`PE p`): 1, "Prose may link to a fact" in the
  [fact homes policy](../policies/fact-homes.md).

Each prohibition over an observable event is a safety property: "never `e`"
is `G ¬e` over a trace of events. An obligation with a deadline, such as
"before you finish, run the checks", is also safety, because the violation is
visible at the deadline. An obligation with no deadline is liveness. A
permission needs no check, but it limits the checks: a checker must not report
the permitted act.

### Which could become checkable rules

"Observable" means the event leaves a trace that a script can read: a file, a
commit, a diff, a pull request event, or a tool call that a hook sees.

| Group | Count | Matches (file:line) | Why |
| --- | --- | --- | --- |
| Already checked | 6 | AGENTS.md:45 and track-work:10 (issues by hand); AGENTS.md:53 (version and pins); goal-evidence:11, 14, 15 | A [hook](../../.codex/hooks/block-issue-writes.py) blocks the issue write. AGENTS.md cites a script for the pins. The goal schema and tests check the evidence fields, as the policy says. |
| Checkable, no check found | 10 | AGENTS.md:51 (`[[term]]`), 55 (merge), 96 (npx); apply-ubiq:30 (`**/*.md`), 65 (glob a manifest); compose-ubiq:68 (only these differences); maintain-ubiq:99, 102 (upgrade once a pass), 179 (no skill text this pass); fact-homes:21 (diagrams) | Each names an event in a file, a diff, a merge, or a command. "Upgrade once a pass" and "no skill text this pass" need the pass to map to a trace, such as one pull request. Diagrams are checked only when they opt in (W015). |
| Judgment or not observable | 13 | AGENTS.md:49 (write around a rule); apply-ubiq:11 (by hand), 38 (weaken a check), 65 (invent an inventory); compose-ubiq:29, 33, 75; maintain-ubiq:9, 128, 159, 200; fact-homes:23 (permission), 68 (regenerate on save) | Each needs intent ("only to remove a warning", "solely because"), a quality call ("must change together"), or an event outside the repository (an editor save, the owner's request). "Weaken a check" is partly observable, such as a lower severity in `ubiq.yaml`, but the general case is judgment. |

So about half of the deontic sentences (16 of 29) name an observable event.
Six of those already have a check.

### Why not Standard Deontic Logic

SEP section 2.1 gives Standard Deontic Logic (SDL): the tautologies, `OB-K`
(`OB(p → q) → (OB p → OB q)`), `NC` (`OB p → ¬OB ¬p`), modus ponens, and
`OB-NEC` (if `⊢ p` then `⊢ OB p`). Two points argue against adding SDL
operators to the record language now:

- A checker does not need `OB` to check a prohibition. "Never merge a pull
  request" is checked as `G ¬merge_by_agent` over the events. The `OB` adds a
  reading of the sentence, not a check.
- Conditional duties are hard in SDL. SEP section 4 describes Chisholm's
  puzzle: with conditionals read as material, the four premises lose either
  consistency or independence, and "it is now virtually universally
  acknowledged that Chisholm was right". The instructions have conditional
  duties, such as "If the reference is wrong, fix the text"
  ([compose-ubiq](../../skills/compose-ubiq/SKILL.md)).

ACE gives no help here. Its construction page lists the modals, and its
interpretation page has no modal rules
([Attempto note](attempto-controlled-english.md#construct-table)). The one
rule about modals there blocks anaphora: an antecedent in a sentence with a
modal auxiliary is not accessible (I-8.4).

## Recommended first fragment

Temporal: add "once `q`, `p` stays" and "after `q`, never `p`", the stable
form `G(q → G p)` from SEP section 11.1. Add "within `k` steps" as a bounded
response. All three are safety. The prototype's "does not change" rules
already have this shape for one action. This fragment extends them to a
sequence of actions.

For each construct, the test is the Attempto note's two checkers:

- Lean: over a finite model, a proposition that every action sequence of
  length up to `k` keeps the property, closed by `decide`. The full theorem
  quantifies over `Reachable` and is proved by induction, or stays as `sorry`
  and ubiq tracks it as an open obligation.
- Hypothesis: a `RuleBasedStateMachine` with one `@rule` for each action and
  the property as an `@invariant`, which Hypothesis runs after every step.

Both should agree on every sequence up to depth `k`. That agreement is the
check, and the depth is part of the result.

Leave out: unbounded "eventually", strong "until", and fairness (`GF p`,
`FG p`). No finite check refutes them, and the prototype has no variant to
prove them in Lean.

Deontic: no fragment yet. The 10 checkable prohibitions are safety properties
over events, so they need no deontic operator: each one is a `G ¬e` rule over a
named trace (a pull request's commits, its diff, or a session's tool calls).
They pass the two-checker test, but only as temporal rules, and each would add
little over a short script. A deontic fragment would be worth its cost when
records state conditional duties that a checker must keep apart from the facts.
The sample has a few such duties, and SEP section 4 shows that SDL does not
read them well.
