---
name: schema-field-names
question: 460
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-21
by: "An agent proposed it for step schema-fields-decision of plan simplification-2"
options: [leave field names to review, a test of this repository alone, a warning that compares names across the bound schemas with a reason in the schema, a warning with no exemption]
outcome:
  - "`ubiq check` compares the property names of the record schemas: the schemas that the configuration binds with `format: frontmatter`, and the schema files they reference. A schema bound to a data file of another tool, such as a vendored GitHub workflow schema, is not compared. It reports W035 (`field-name`) in the schema file, at the property. The shape of a property is its schema with each `$ref` resolved and without annotation keywords such as `description`, `default`, and the `x-ubiq` keywords."
  - "Plural rule. When one property name is another with `s` or `es` added, the plural holds a list whose items have a shape of the singular. W035 reports a plural that does not."
  - "One-or-many rule. W035 reports a property that allows a value and also a list of that value, such as an integer or a list of integers."
  - "One-shape rule. W035 reports a property name that has two different shapes in the compared schemas, at each property after the first. A property under `if`, `then`, `else`, or `not` narrows a property that the schema declares elsewhere, so it is not compared. A keyword beside a `$ref` is laid over the target's shape, so one that only annotates a property of the target, as `x-ubiq-constant` on a plan step's `review.by` does, is not a second shape."
  - "A property can carry `x-ubiq-name: \"<why>\"`, a non-empty string that says why its name stands. No rule reports that property, and the one-shape rule does not compare it. A value that is not a non-empty string is E008, and so is the annotation on a schema that is not a property."
  - "In this repository, `issue` and `issues` pass the plural rule. `scenarios` on a symbol, `checks`, and `steps` on a plan carry a reason: each names a different thing than its singular. `pr` carries a reason for the one-or-many rule: one pull request is the common case, 326 places write one number and 12 write a list, and a rewrite would change every plan. `readme` on a skill and on an overlay carries one too: a record names one README or a list of them."
  - "Three names become one shape, and no record changes. The `name` of a goal becomes a slug, as every goal's name already is. `requires` on a goal criterion becomes a list of slugs, as on a feature, because both name features. `support[].feature` on a criterion rejects the placeholder words that a symbol's `feature` rejects."
  - "The other names that differ carry a reason: `status` has the lifecycle of its kind, `id` has the form of its namespace, the `name` of a support record carries a version, `requires` on a plan step may name a step of another plan as `PLAN/STEP`, and the `reason` of a support record is free text while the `reason` of a moved step is one of a fixed set."
  - "The forms that cite a test stay as they are. A group in `checks:` and a node id in `edits[].test` are the two forms of decision 0042. `support[].check` is a location, like `implementation` beside it, because a check can be a command and not a test."
  - "`ubiq check` reports E020 for an `edits:` entry whose test the same criterion, step, or feature does not cite in `checks:`, at the line of the entry. The rules of `scripts/cited_test_edits.py` that compare with the merge base stay in that script."
  - "A repository test asserts that `ubiq check` on this repository reports no W035."
---

# Report schema field names that look alike and differ

`question` is #460, the issue of plan [simplification-2](../plans/simplification-2.md), whose
section "Schema field steps" lists the findings. `closes` is false, because that issue tracks
the plan's other steps.

## The question

A record's reader learns a field name once. In this repository's schemas, some names that
look alike hold different things:

- `check` on a criterion's `support` entry is a `{path, anchor}` location, and an entry of
  `checks` is a group of tests. `scenario` is the constant `true`, and `scenarios` on a symbol
  is a list of names.
- `pr` holds one number or a list of numbers, while an issue has `issue` and `issues`.
- `name` is a slug on most kinds, any text on a goal, and a name with a version on a support
  record. `requires`, `id`, and `status` also differ between kinds.
- Three fields name a test, each in its own form.

`ubiq check` validates each record against its schema. It compares no schema with another, so
nothing reports a new field whose name misleads. A reviewer finds it, or nobody does. Should
ubiq report it, and what may differ on purpose?

## Options

- **Leave field names to review.** It costs nothing. The cases above passed review.
- **A test of this repository alone.** A test walks `.ubiq/schemas` and applies the rules. It
  is cheap, and it needs no new code in ubiq. Another repository that adopts ubiq gets nothing,
  and an intended difference needs an allowlist in the test, away from the field it explains,
  which the [fact homes policy](../policies/fact-homes.md) forbids.
- **A warning that compares names across the bound schemas, with a reason in the schema.**
  `ubiq check` reports a pair of names that breaks a rule, and a property says why its name
  stands. It is the form of decision 0051's `x-ubiq-constant`: the reason sits on the field, and a
  reviewer of the schema reads it.
- **A warning with no exemption.** Every pair must conform. `status` then needs a different
  name on each kind, and `pr` must change in every plan. The cost is far above the gain.

## The decision

Take the third option. Three rules decide a report, and each one is mechanical:

- **Plural.** `issues` is a list of what `issue` holds, so a reader of one knows the other. A
  plural that holds something else is reported.
- **One or many.** A field that takes a value or a list of it makes each reader handle both
  forms. It is reported, and a schema that keeps it says why.
- **One shape.** A name with two shapes is reported at each later place, so each place that
  differs says why.

A warning does not fail `ubiq check`. The repository test that asserts no W035 makes each
report a choice in this repository: fix the name, or write the reason.

### What changes in this repository

Most findings keep their name and gain a reason, because a rename would touch many records
for a small gain. `pr` is the largest case: a single form would change every plan, and every
open pull request that edits a plan would conflict. Three findings are real differences that nothing intends, and they are fixed without a change
to a record: a goal's `name` allowed any text, a criterion's `requires` allowed any text, and
a criterion's `support[].feature` allowed the placeholder words that the scanner skips.

### Test citations

The plan section counted three forms that cite a test. Two of them are the forms of
[decision 0042](0042-grouped-checks.md), which stay. The third is not a test citation:
`support[].check` is a location in a file, and one of the 47 support entries points at a
command, `npm run cucumber`, not at a test function. It stays a location.

One gap is real. `edits[].test` must name a test that the record cites in `checks:`, and only
[cited_test_edits.py](../../scripts/cited_test_edits.py) checks that, in CI. That rule needs no
merge base, so `ubiq check` reports it as E020, as it reports a citation of a test that does
not exist.

### Scope

The first prototype compared every bound schema and reported 44 pairs. Most came from the
vendored schemas of GitHub workflows, actions, and pre-commit hooks, whose names this
repository does not choose and which cannot carry a reason. The rules are about the names a
reader of records learns, so W035 compares the schemas bound with `format: frontmatter`. The
command catalog is a JSON file, so `group` and `groups` are not compared.

## Open points

- A reason is never reported as stale. A schema is reused by a repository that binds it
  without its partner: `symbol.yaml` alone has `scenarios` and no `scenario`. Staleness then
  differs between repositories, so the prototype does not report it, and a reason that no
  longer applies stays until a reviewer removes it.

- Whether `pr` should become one form. The reason keeps both forms; a later decision can
  choose one when few pull requests are open.
- Whether `scenario` and `scenarios` should be renamed. They name different things on
  different kinds, and the reason says so.
