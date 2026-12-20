# What ubiq makes checkable

[Back to the guide](guide.md)

A repository's rules are written in prose, and prose is usually checked by a
person who reads it. Each mechanism below moves one kind of claim from that
reading to a command that exits non-zero. The last column is the judgment that
remains. The aim is to make that column small and explicit, not empty.

Draft: the owner has not reviewed this page. The goals and decisions it links
to are authoritative where they differ.

## The mechanisms

| Mechanism | A command decides | A person still judges | State |
| --- | --- | --- | --- |
| Frontmatter and a JSON Schema | A record has the fields and value shapes that its kind requires | Whether the values are true | `ubiq check` ([schema validation](schema-validation.md)) |
| Marked names and a glossary | Each marked name resolves to exactly one record, and a rename fails where the old name remains | Whether the definition says what the author means | `ubiq check` ([spec](spec.md#reference-kinds)) |
| CUE rules | Cross-field rules that JSON Schema cannot state | Whether the rule is the right rule | `cue vet`, in the [no-code recipe](no-code-checks.md) |
| Gherkin scenarios and cited tests | A criterion's behavior, by running it, and its issue closes when the run passes | Whether the scenario states the intended behavior | The sync ([cited tests](github-sync.md#cited-tests)) |
| Vale styles | Writing rules for prose | Whether the prose is clear beyond those rules | `vale`, in the [no-code recipe](no-code-checks.md); it runs on the sample repository and, with the glossary's vocabulary, on this repository's live docs (`scripts/check_vale.sh`) |
| A limited vocabulary for identifiers | Each word of a public identifier occurs in an approved term | Whether the term is the right word | Built in part ([decision 0014](decisions/0014-identifier-vocabulary.md)): E025 checks each public name against its term, W033 lists the words that no glossary term contains; the order of the words is not checked |
| English as the edited source | A module's frontmatter is derived from its English and checked as current | Whether the English states the design | Decided in [decision 0008](decisions/0008-english-source.md); not built |

No check on this page needs an AI model. An agent can write a record; a person
or a CI runner can reproduce every result.

## How the mechanisms combine

Each mechanism covers a gap that the one before it leaves:

1. A schema fixes the shape of a record, so a field cannot be missing or mistyped.
2. A glossary fixes what each name refers to, so two records cannot mean different
   things by one name.
3. CUE and scenarios fix what the values must satisfy and what the behavior must
   do, so a record that has the right shape and the right names can still fail.
4. A limited vocabulary reduces what a sentence can mean, so more of the prose
   becomes something a command can read.

After each step, less of the repository depends on a reader's interpretation,
and the part that does is named.

## What remains judgment

Ubiq cannot tell whether a definition is true, whether a rule is wise, or whether
a scenario describes what the owner wants. Where no test can decide a criterion,
its record keeps a `review` whose `untestable` field says why, and `ubiq check`
reports a review without that reason (W014). The judgment is recorded, not hidden.
