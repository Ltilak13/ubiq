---
name: constant-fields
question: 460
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-20
by: "An agent proposed it for step constant-fields-decision of plan simplification-2"
options: [keep the test allowlist, a record threshold alone, a schema annotation alone, a schema default that W018 exempts, move W018 to an on-demand audit, a record threshold and a schema annotation]
outcome:
  - "W018 reports a field only when at least `constant_fields.min_records` records set it. The setting lives in `ubiq.yaml`, and its default is 3."
  - "`constant_fields.min_records` is a whole number of 2 or more. Any other value is E008."
  - "A schema field can carry `x-ubiq-constant: \"<why>\"`, a non-empty string that says why the field has one value. W018 does not report that field."
  - "An `x-ubiq-constant` value that is not a non-empty string is E008, as for a bad `x-ubiq-ref`."
  - "When a field that carries `x-ubiq-constant` has two or more values across the records that set it, the annotation is stale. W018 reports it in the schema file, at the annotation, and asks to remove it."
  - "`CONSTANT_FIELDS` leaves `tests/test_unrouted_steps.py`. The repository test asserts that `ubiq check` on this repository reports no W018."
  - "Plan field `steps.*.review.by` carries `x-ubiq-constant`, because one owner signs every review in this repository. Overlay field `routes` carries it too, because each skill hands failing ubiq checks to `maintain-ubiq`, the one skill that fixes them."
  - "The shipped features `met-at-backfill` and `step-pr-drift` drop `priority: P2`. The sync labels only an open issue, and the issue of a shipped feature is closed."
---

# Let a young or policy-constant field pass W018 without a test allowlist

`question` is #460, the issue of plan [simplification-2](../plans/simplification-2.md), which
owns the noise of the warnings: its steps `warning-noise` and `default-departures` exempted
the first two kinds of W018 finding that need no fix. `closes` is false, because that issue
tracks the plan's other steps.

## The question

W018 (constant field, [spec](../spec.md#diagnostics)) reports a frontmatter field that
has one value in every record that sets it, once two or more records set it. Two causes give a
finding that needs no fix:

- **A young collection.** The first two records of a new collection agree by chance. A new kind
  of record, such as the trial and persona records of the proposed [trials](../plans/trials.md)
  plan, warns on fields such as a run count or a pass mark until a third record differs.
- **A field constant by policy.** `steps.*.review.by` is `Ltilak13` in every plan that has a
  review, because one owner signs every review in this repository. The field is right, and it
  will have one value until a second person signs.

The only remedy today is `CONSTANT_FIELDS` in
[test_unrouted_steps.py](../../tests/test_unrouted_steps.py). The repository tests fail on any
W018 for a field that the set does not list, so each new collection fails them until someone
adds a line. The reason for each line lives in a test comment, away from the field it
explains, which breaks the [fact homes policy](../policies/fact-homes.md).
[AGENTS.md](../../AGENTS.md) calls such an allowlist the defect of the rule, not a fix.

## Options

- **Keep the test allowlist.** It costs nothing now. Each new collection still fails the
  repository tests, and the reasons stay in a test.
- **A record threshold alone.** A setting raises the number of records that must set a field
  before W018 reports it. It ends the findings of a young collection. It cannot end a finding
  of a field constant by policy: `review.by` is set in 17 plans, and no useful threshold hides
  it.
- **A schema annotation alone.** The field says why it has one value. It ends the findings of a
  policy constant. For a young collection it forces an annotation that is false: the run count
  of a trial is not constant by design, and the annotation would go stale with the third trial.
- **A schema default that W018 exempts.** W018 already exempts a boolean that holds its
  `default`, and a value that departs from it while a record omits the field. A default fits a
  field whose usual value is known before any record exists. `review.by` has no default worth
  writing into the schema, and a field of a young collection has no usual value yet.
- **Move W018 to an on-demand audit.** `ubiq check` stops reporting it, and a command lists
  constant fields when someone asks. No one asks, so a field that truly holds no information
  stays unnoticed. The warning is useful because it appears in every check.
- **A record threshold and a schema annotation.** This is the outcome. Each cause gets its own
  remedy, and each remedy says why in the place that owns the fact: the threshold in
  `ubiq.yaml`, the reason in the schema beside the field.

## What changes

```yaml
# ubiq.yaml
constant_fields:
  min_records: 3   # the default; W018 needs at least this many records that set a field
```

```yaml
# .ubiq/schemas/plan.yaml, in a step
review:
  $ref: tracking.yaml#/properties/review
  properties:
    by:
      x-ubiq-constant: "One owner signs every review in this repository."
```

- The setting is a mapping named after the warning, `constant_fields`, as `restated_values`
  configures W008. A mapping leaves room for later settings of the same check without a second
  top-level key. The loader in [config.py](../../src/ubiq/config.py) rejects an unknown key, a
  value that is not a whole number, and a value below 2 (E008). At 1, every field set by one
  record would warn, which is the case W018 exempts now.
- The annotation follows `x-ubiq-ref`: one `x-ubiq-` key on the schema object of the field.
  The schema loader checks it with the other annotations, so a bad value is E008 for the
  binding.
- A stale annotation is a W018, not a new code. It is the same check, run from the other side:
  the field it names has more than one value. The message says to remove the annotation.
- `constant_field_diagnostics` in [schemas.py](../../src/ubiq/schemas.py), the spec entry of
  W018, and [schema validation](../../skills/apply-ubiq/references/schema-validation.md) state
  the threshold and the annotation.

## What it does on `main`

With the default of 3, W018 still reports the three fields that `CONSTANT_FIELDS` lists today,
because each of them is set in 3 or more records:

| Field | Records | Cause | Fix |
| --- | --- | --- | --- |
| plan `steps.*.review.by` | 17 | one owner signs every review | `x-ubiq-constant` with that reason |
| overlay `routes` | 3 | every overlay that routes names `skill:maintain-ubiq` | `x-ubiq-constant`: skills hand failing checks to the one skill that fixes them |
| feature `priority` | 3 | `P2` in one planned and two shipped features | drop `priority` from the two shipped features |

The threshold changes no finding on `main` today. It applies to the next new collection, which
is the case that fails the repository tests now.

`routes` is a route edge (`edges.route.fields` in [ubiq.yaml](../../ubiq.yaml)): each value
draws an edge in `ubiq graph`, and [track-work](../../.ubiq/overlays/track-work.md) and
[compose-ubiq](../../.ubiq/overlays/compose-ubiq.md) say in their own words that they hand
failing checks to maintenance. The one value is the design, so it gets a reason. A second
route target makes the reason stale, and W018 says to remove it.

`priority` is read by `feature_desired` in [sync.py](../../src/ubiq/tracking/sync.py), which
labels a feature's issue, and by `ubiq graph`, which marks a record by its priority. The sync
labels an open issue only (`_fact_priority`), and `met-at-backfill` and `step-pr-drift` are
shipped, so their issues are closed. The field on them labels only a regression issue that a
failed proof opens, and the priority of a regression is not the priority the feature had while
it was planned. No policy makes every feature `P2`, so the field gets no reason. Only the
planned `pr-body-check` keeps it, where it labels the issue that the sync opens.

## What this does not settle

- **Whether another check needs a threshold.** W017 and W022 keep their own sets in
  `test_unrouted_steps.py`. Each of those lists records that are waiting for work, not facts
  about a field, so this decision leaves them.
- **A per-binding threshold.** One threshold serves the whole repository. A collection that
  needs another can ask for a per-binding setting later; nothing here needs one.
