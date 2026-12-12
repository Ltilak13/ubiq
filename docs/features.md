# Features and adoption order

Ubiq describes its own features the way it asks you to describe yours: one record
per feature in [`src/ubiq/features/`](../src/ubiq/features/), checked by
[the feature schema](../.ubiq/schemas/feature.yaml). Each record names

- `requires`: the features it builds on. A name that is no feature fails `ubiq check` (E006).
- `codes`: the diagnostic codes the feature owns. A test keeps them equal to the
  [diagnostics list](spec.md#diagnostics), with each code owned once.
- `config`: the `ubiq.yaml` keys that show a repository uses the feature, such as `edges.external`.
- `docs` and `summary`: where it is specified, and one line for the plan.
- `status`: `shipped` (the default when absent) or `planned`. See [Planned features](#planned-features).
- `issue`, `priority`, `pr`: optional [tracking fields](spec.md#tracking-fields-and-x-ubiq-ref).

The records are the files in [`src/ubiq/features/`](../src/ubiq/features/); `ubiq plan` lists them in adoption order.


## Adoption checks

These shipped capabilities keep the repository’s own records and changes reviewable.

<!-- ubiq:readme:start -->
- **change-review**: [Review of the records a change touches and the callers it affects.](../src/ubiq/features/change-review.md#summary)
- **symbol-records**: [Check declared Python symbol contracts and resolve their owning features.](../src/ubiq/features/symbol-records.md#summary)
- **restated-values**: [Warn when a record's prose restates the value of one of its own frontmatter fields.](../src/ubiq/features/restated-values.md#summary)
<!-- ubiq:readme:end -->

## `ubiq plan`

```bash
ubiq plan                  # every feature in adoption order
ubiq plan --next           # features this repository has not adopted whose requirements it meets
ubiq plan --next --used query   # also count a feature that `ubiq.yaml` cannot show
ubiq plan --json
ubiq plan --features DIR   # plan your own feature records instead of ubiq's
```

The order puts a feature after everything it requires; features that are ready
together list alphabetically. `ubiq plan` exits 1 and names the loop when
features require each other, or the name when a requirement is no feature.

`--next` reads `ubiq.yaml` in `--root`. A feature counts as used when one of its
`config` keys is set, when `--used` names it, when it is the glossary and the
repository has a glossary, or when a used feature requires it. Features with no
`config` key (such as `query`) are used only when named with `--used`.

## Planned features

A feature with `status: planned` is work in flight: its record exists so other
records can `requires` it and so the work has an issue, but nobody can adopt it yet.

- `ubiq plan` and `ubiq plan --next` leave planned features out of the adoption
  order and number only shipped features. `ubiq plan --json` lists the planned
  names under `planned`. `--used` may not name a planned feature.
- A planned feature may require planned or shipped features. A shipped feature
  that requires a planned one fails `ubiq plan`, because it could not be adopted.
  Cycles are still found across both statuses.
- `codes` stays required and keeps its pattern. A planned feature declares the
  codes it will own, and they need not be in the [diagnostics list](spec.md#diagnostics)
  yet. A test checks that the shipped features' codes match the list, so they must
  be documented when the record becomes `shipped`. No code may be owned twice.
- `docs` must still be a `docs/` path; point it at the nearest existing section
  until the feature's own section lands.
- With a `kind: feature` entry under `sync.records`, [`ubiq sync github`](github-sync.md#feature-records)
  gives a planned feature without `issue` an issue, and closes the issue of a
  shipped feature. Prove it: cite the tests that prove it in `checks:`, or set
  `scenario: true` and tag cases `@<name>` in `<record>.feature`. The issue then closes
  when they pass on `main` ([cited tests](github-sync.md#cited-tests)). Only a feature that
  no test can prove ships by `status: shipped` with a `review` (`by`, `note`, `at`, `date`,
  and why it is `untestable`). `ubiq check` reports W011 for `status: shipped` with no proof.
