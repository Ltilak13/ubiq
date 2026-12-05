---
name: gherkin-migration-order
question: 143
status: accepted
decided: 2026-12-05
by: Lucas accepted it in the 2026-12-05 design review
options: [migrate every test module, migrate record-level behavior first, keep the existing pytest suite]
outcome:
  - Migrate record-level and workflow behavior first, in this order, starting with record scenarios, plan records and lifecycle, criterion scenarios, then the no-code dogfood scenarios.
  - Keep parser, scanner, resolver, schema, and engine edge cases in Python; their tests are implementation-level regression coverage rather than user-facing specifications.
  - A new user-visible behavior prefers a tagged Gherkin scenario. A test cited in `checks:` is also proof. The end goal is a scenario for every user-visible behavior. A new parser or internal invariant gets a focused Python test.
  - pytest-bdd remains the runner and the Python suite remains required; migration does not delete equivalent regression coverage.
closes: false
---

# Order for migrating tests to Gherkin

The [Gherkin binding decision](0002-gherkin-binding.md) selects pytest-bdd, but it does not require every
assertion to become a scenario. The boundary is the contract: a scenario states
what a repository author or agent can observe, while a Python test can pin a
parser branch, an error location, or an internal invariant without pretending
that implementation detail is a product behavior.

## Migration order

1. `tests/test_record_scenarios.py` establishes the smallest record-level
   vocabulary and step fixtures.
2. `tests/test_plan_records.py` and `tests/test_feature_lifecycle.py` move the
   frontmatter workflow and lifecycle rules that consume those records.
3. `tests/test_criterion_scenarios.py` moves criterion-to-scenario evidence and
   issue outcomes.
4. `tests/test_no_code_checks.py`, `tests/test_dogfood_diagrams.py`, and the
   remaining no-code workflow tests move once their shared steps are stable.

Parser and engine edge cases stay in Python: `test_markdown.py`,
`test_regressions.py`, `test_scan_errors.py`, `test_schemas.py`, resolver and
graph traversal tests, and tests whose purpose is an exact diagnostic shape.
These tests still run in CI. A record can cite their pytest node IDs as evidence.

A new behavior that a repository author can invoke or observe should prefer a
tagged Gherkin scenario. A test cited in `checks:` is also proof. The end goal
is a scenario for every user-visible behavior. New syntax, parser recovery, or internal data
structure invariants add focused Python tests instead; neither category is a
reason to remove the other.
