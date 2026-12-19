---
name: checkable-contracts-evidence-goal
status: proposed
summary: Validation outcomes, assessment evidence, and limits of judgment
criteria:
  AC1:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #73 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [73]
  AC2:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #74 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [74]
  AC3:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #75 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [75]
  AC4:
    assessment: deferred
    support:
    - feature: criterion-scenarios
      implementation:
        path: src/ubiq/proof.py
        anchor: def criterion_met(
      check:
        path: tests/test_criterion_scenarios.py
        anchor: def test_a_failing_scenario_after_its_issue_closed_opens_a_regression(
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #76 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence. Evidence so far: Scenario criteria are reassessed on every run of main, and a failure opens a regression issue. Judged criteria rely on the advisory review freshness report, and conflicting evidence is not modeled."
    issues: [76]
  AC5:
    assessment: deferred
    support: []
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #77 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence."
    issues: [77]
  AC6:
    assessment: deferred
    support:
    - feature: criterion-scenarios
      implementation:
        path: src/ubiq/tracking/sync.py
        anchor: def goal_issue_desired(
      check:
        path: tests/test_criterion_scenarios.py
        anchor: def test_the_goal_issue_closes_when_every_criterion_holds(
    gap: "Deferred under the work-in-progress limit in `docs/goals/README.md`: this goal is `proposed`, so no work on it is scheduled. Issue #78 is closed as not planned. To schedule it, reopen the issue, set a `priority`, and replace this gap with the specific missing evidence. Evidence so far: A goal issue closes only when every criterion holds, including assessed_in criteria. Subgoal decomposition through part_of is not aggregated yet."
    issues: [78]

---

# Goal: checkable contracts and evidence

Existing related evidence does not establish completion of this goal.

## Objective

Make declared contracts checkable and assessments traceable to evidence. Report
structural conformance separately from semantic correctness, completeness, and judgment.

The [domain model goal](domain-schema-goal.md) owns the contracts. This goal owns
what validation establishes and what remains unknown. It uses typed relationships
from [composable knowledge](composable-knowledge-goal.md).

## Validation and judgment

Check required fields, allowed values, references, target types, and declared
relationship constraints. Identify the source location and the failed contract.
Report unsupported checks explicitly. A valid record does not establish a true claim.

Goals, principles, traits, and ideas can have their own schemas. Observable criteria
make some claims testable. A principle such as preserving ownership needs concrete
policies and evidence. Its existence in the graph does not prove compliance.

Evidence must identify the claim it supports, its source, its scope, and remaining gaps.
Separate deterministic results from human or model assessments. Record uncertainty
and the conditions under which evidence becomes stale. An unchanged anchor cannot
prove unchanged behavior. Conflicting judgments require an explicit resolution.

Define parent completion rules before aggregating subgoal assessments. A motivation
link or a completed child cannot establish that the parent's constraints are satisfied.

## Strength of guarantees

Keep different kinds of checks distinguishable. The following categories
describe what a result establishes, not a single score or a mandatory ladder.

| Check | Establishes within its scope |
| --- | --- |
| Reference resolution | An identity resolves to an allowed target. |
| Structural conformance | A value satisfies its declared schema. |
| Relationship integrity | Declared edges satisfy graph constraints. |
| Behavioral verification | A specified check or scenario passed for its inputs and conditions. |
| Semantic assessment | A reviewer judged a claim against stated evidence. |
| Formal proof | A formal checker accepted a proof of a specified proposition under stated assumptions. |

The Curry-Howard correspondence relates propositions to types and proofs to
terms of those types in suitable formal systems. For example, see
[Lean's propositions and proofs](https://lean-lang.org/theorem_proving_in_lean4/find/?domain=Verso.Genre.Manual.section&name=propositional-logic).
This does not make a prose claim a formal proposition, a passing test a
universal proof, or a schema validator a theorem prover. The strength of a
result depends on the actual contract, checker, assumptions, and coverage.

Explore delegating structural checks to JSON Schema or CUE, program types to
language compilers, runtime checks to tools such as Zod, behavioral contracts
to scenario and test runners, graph constraints to suitable graph checkers,
and formal propositions to a proof assistant such as Lean. Ubiq should
connect a claim to the contract, artifact, verifier, result, scope, and
provenance rather than recast heterogeneous results as equivalent proofs.

A reproducible external result should record the checked artifact revision,
contract or proposition identity, checker and version, relevant inputs and
assumptions, and outcome. Distinguish a failed check from an unavailable or
unsupported check. A proof of the wrong specification does not establish
the desired behavior. Retain human judgment for questions that have not
been made checkable or formalized.

These are design considerations for stronger verification, not a claim of
current integration or a change to this goal's deferred criteria.

## Existing obligations and evidence

[Domain model AC4–AC5](domain-schema-goal.md#acceptance-evidence) retain the requirements
for actionable errors and reproducible validation. Their assessments and implementation
references remain authoritative there. [Goal assessment conventions](README.md#assessment-and-evidence)
define the current provisional schema and its limits. The new criteria below remain
unassessed until their full scope receives review.

## Acceptance evidence

The goal is achieved when:

1. AC1: Checks distinguish record conformance, relationship integrity, evidence coverage, and semantic assessment in representative reports.
2. AC2: Invalid records and relationships produce actionable locations and contract failures, while unsupported checks remain visible.
3. AC3: Each completion claim identifies its criteria, evidence sources, scope, unresolved gaps, and review provenance.
4. AC4: Changed or missing evidence triggers reassessment under explicit freshness rules, with tests for stale and conflicting evidence.
5. AC5: Examples connect goals to principles, qualities, and ideas while distinguishing structural validity from behavioral or moral judgment.
6. AC6: Parent completion follows an explicit aggregation rule and checks applicable constraints, with adverse cases for incomplete or conflicting subgoals.

Each evidence diagram shows what a criterion tracks and what evidence its
record cites. The issue links track the work. The criterion's cited tests
decide whether it holds. Refresh these views with `ubiq maps --write`.

<details>
<summary>AC4 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC4 base=f6f0dea861b7 -->
```mermaid
flowchart TD
  accTitle: Does checkable-contracts-evidence-goal meet AC4, and what supports it?
  accDescr {
    AC4 is deferred.
    Tracked by issue #76.
    Supported by criterion-scenarios, which cites tests/test_criterion_scenarios.py test_a_failing_scenario_after_its_issue_closed_opens_a_regression.
  }
  goal["checkable-contracts-evidence-goal"]
  criterion["AC4 (deferred)"]
  issue_76["Tracking issue #35;76"]
  feature_1["criterion-scenarios"]
  check_1["tests/test_criterion_scenarios.py#35;def test_a_failing_scenario_after_its_issue_closed_opens_a_regression("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_76
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click issue_76 "https://github.com/Ltilak13/ubiq/issues/76"
  click feature_1 "../../src/ubiq/features/criterion-scenarios.md"
  click check_1 "../../tests/test_criterion_scenarios.py#L249"
```

**Open the records**

- [Tracking issue #76](https://github.com/Ltilak13/ubiq/issues/76)
- [criterion-scenarios](../../src/ubiq/features/criterion-scenarios.md)
- [tests/test_criterion_scenarios.py#def test_a_failing_scenario_after_its_issue_closed_opens_a_regression(](../../tests/test_criterion_scenarios.py#L249)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC6 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC6 base=ca09a166dae1 -->
```mermaid
flowchart TD
  accTitle: Does checkable-contracts-evidence-goal meet AC6, and what supports it?
  accDescr {
    AC6 is deferred.
    Tracked by issue #78.
    Supported by criterion-scenarios, which cites tests/test_criterion_scenarios.py test_the_goal_issue_closes_when_every_criterion_holds.
  }
  goal["checkable-contracts-evidence-goal"]
  criterion["AC6 (deferred)"]
  issue_78["Tracking issue #35;78"]
  feature_1["criterion-scenarios"]
  check_1["tests/test_criterion_scenarios.py#35;def test_the_goal_issue_closes_when_every_criterion_holds("]
  goal -->|criterion| criterion
  criterion -->|tracked by| issue_78
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click issue_78 "https://github.com/Ltilak13/ubiq/issues/78"
  click feature_1 "../../src/ubiq/features/criterion-scenarios.md"
  click check_1 "../../tests/test_criterion_scenarios.py#L258"
```

**Open the records**

- [Tracking issue #78](https://github.com/Ltilak13/ubiq/issues/78)
- [criterion-scenarios](../../src/ubiq/features/criterion-scenarios.md)
- [tests/test_criterion_scenarios.py#def test_the_goal_issue_closes_when_every_criterion_holds(](../../tests/test_criterion_scenarios.py#L258)
<!-- /ubiq:map -->

</details>
