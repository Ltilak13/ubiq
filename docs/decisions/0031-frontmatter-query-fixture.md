---
name: frontmatter-query-fixture
question: 76
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-16
by: proposed in a Claude Code session on 2026-12-16, for step frontmatter-query-decision of plan trials
built: false
options: [make each frontmatter-bound file a query record, keep a hand-kept knowledge model beside the fixture, let the agent read frontmatter with shell tools, keep a recorded review for AC6]
outcome:
  - "A `schemas` entry of `ubiq.yaml` with `format: frontmatter` may name `records: KIND`. `ubiq query` then returns each file the entry selects as one record of that kind. The record is the file's frontmatter mapping, its `id` is the file's `name`, and its `metadata.file` is the path. A file whose `name` is not a string is no record, and its schema still reports it. Nothing in the body is read. An entry without `records` behaves as it does today."
  - "The `schema-form` fixture opts in with `records: skill`, so `ubiq query --kind skill` answers about the 39 skills of the fixture from their frontmatter alone. The pinned overlap results do not read the entry."
  - The agreed facts are the ten questions of the answer key `docs/trials/frontmatter-query.key.json`. They ask for a field of a named skill, a count over a field, the folder that holds a skill, and a list of the skills that declare a field. Each answer comes from frontmatter or from the path that `metadata.file` gives. The key sits outside the fixture, so the agent never sees it, and a test recomputes every answer from the fixture, so the key cannot drift from it.
  - "The \"most\" of AC6 is 0.8. A run passes when at least 8 of the 10 answers match the key. The trial makes 5 runs and passes at 4, so one run in five may miss."
  - The trial record is `frontmatter-query`, with a new persona `query-adopter` that may read the query and guide docs and run `ubiq`, and may not open a Markdown body. Setting AC6 to the trial waits for a committed result, as AC4 does for the schema-form trial, because a result needs an agent run that no pull request of this plan makes.
---

# Make each frontmatter file a query record, and settle the key and the rate

Criterion AC6 of the [domain model goal](../goals/domain-schema-goal.md) asks for queries that
show frontmatter holds most agreed facts about each file, without reparsing the Markdown body.
Step `frontmatter-query-trial` of the [trials plan](../plans/trials.md) proves it with a trial: a
new adopter answers questions about the skills fixture with `ubiq query`. The trials lead found
that the step cannot start. [query.py](../../src/ubiq/query.py) reads `x-ubiq.collections` records
from a document that a schema binds, and a frontmatter binding yields one mapping per file with
no `id` and no collection, so `ubiq query` returns nothing for the fixture. The step also needs
a key, the agreed facts, and a rate, the meaning of "most". This decision settles the query
model, the key and the rate.

`question` is #76, the issue of the trials plan, as for [decision 0023](0023-trials-outside-ci.md),
and `closes` is false because that issue tracks the plan's other steps.

## Options

**Make each frontmatter-bound file a query record (recommended).** The binding says which kind
its files are, and `ubiq query` returns each file as one record. It changes the thing AC6 is
about: the trial proves that frontmatter answers questions, so the query must read frontmatter.
The change is one optional field of the `schemas` entry, read in `config.py` and `query.py`, and it adds no schema extension: a frontmatter file has no graph to check, so `x-ubiq`
and its integrity checks stay out of it. Every existing query and binding is unchanged. The cost
is a new public member of `ubiq.yaml`, so the spec and the schema workflow apply when the
prototype is built in full.

**Keep a hand-kept knowledge model beside the fixture.** The query works today on a YAML file
that an `x-ubiq` schema binds, as [the goal governance model](../../.ubiq/knowledge/goal-governance.yaml)
does. The trial then queries a copy, not the frontmatter. A copy that agrees with the
frontmatter proves that someone kept two files in step, and a copy that drifts is a second home
for every fact ([fact homes policy](../policies/fact-homes.md)). It would need records with
evidence snapshots for 39 files and would not show that frontmatter alone answers.

**Let the agent read frontmatter with shell tools.** `grep` or `yq` over the files needs no change
to ubiq. The step says the adopter answers "with `ubiq query`", and the criterion is about what
ubiq's queries show. The trial would prove nothing about ubiq.

**Keep a recorded review for AC6.** [Decision 0023](0023-trials-outside-ci.md) keeps a review for
criteria that need judgment. AC6 does not: a key and a rate decide it, and a review cannot go
stale when the fixture changes.

## The key

The questions cover each kind of fact a frontmatter field or a path gives, so the rate means
something. Two ask for the text of a field (`description`), two for a boolean
(`disable-model-invocation`) with one absent and one true, one for a count over a field (24 of
39), one for a folder (`metadata.file` shows `misc`), one for a count over a folder (7 in
`productivity`), one for the skills that declare a field (4 declare `argument-hint`), one for
that field's text, and one for a nested value (`metadata.credits.author`). The runs follow the schema-form trial: five give a
single bad run room without letting a coin-flip agent pass, and 4 of 5 matches that trial's threshold. A question about a
fact that frontmatter does not hold would test the agent's reading of the body, which the
persona may not do, so none is asked.

The key is JSON, `{"answers": {question: answer}}`, in the format the `key` grader reads
([trials](../trials/README.md#results)). It lives beside the trial record and not in the fixture,
because the runner copies the fixture for the agent. A test recomputes every answer from the fixture
with `ubiq query`, so a change to a skill's frontmatter fails the test until the key follows it, and
the trial's result goes stale by the freshness rule as well.

## The rate

"Most" is 0.8 of the questions in each run, and 4 of 5 runs. A rate of 0.5 would pass an agent
that is wrong about half of what the frontmatter says. A rate of 1.0 would fail a run for one
reworded description, and the criterion says "most", not "all". Ten questions make 0.8 mean eight
right, so two slips are tolerated and three are not. The key compares text for equality after
stripping and case-folding, so a paraphrased `description` is a slip, and the three text answers
(two descriptions and one `argument-hint`) are where a run is likely to lose them. The trial sets both numbers, so the owner's
review of this pull request is the review of what "most" means, as decision 0023 says.

## What the prototype proves

The prototype stacks on this decision. It adds the `records` field, the fixture's opt-in, the
key, the trial record and its persona, and tests that run `ubiq query` on the fixture and grade a
right and a wrong set of answers. It runs no agent: no pull request here makes a paid run, so the
trial has no result and AC6 does not name the trial yet. Accepting this decision builds
nothing more.
