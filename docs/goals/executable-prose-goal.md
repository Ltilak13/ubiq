---
name: executable-prose-goal
status: proposed
criteria:
  AC1:
    assessment: unassessed
    priority: P2
    support: []
    gap: "This repository's AGENTS.md is a checked record (#272), but no preset sets up an agent-configuration repository, and nothing checks that each harness's entry file reaches the same records."
  AC2:
    assessment: unassessed
    priority: P2
    support: []
    gap: "Spec Kit artifacts (spec.md, plan.md, and tasks.md) are not records, and nothing reports a plan or task that names a requirement or term that no longer exists."
  AC3:
    assessment: unassessed
    priority: P3
    support: []
    gap: "No comparison with agent-configuration linkers or spec-driven toolkits is recorded, so Ubiq's distinct findings are claimed, not shown."
---

# Goal: executable prose

This goal defines outcomes and acceptance evidence. It does not claim that Ubiq
supports these outcomes today.

## Objective

Agents run on prose: instruction files, skills, memory, and the specs and plans
that spec-driven toolkits write. That prose is executable, so it needs what code
has: references that resolve, one definition for each name, and a build that fails
when a change breaks either. Ubiq is the linker for that prose.

Linters for agent configuration check each file against a harness's rules, and
spec-driven toolkits produce specs, plans, and tasks. Ubiq links all of them into
one checked graph, so a rename in one place fails where the old name is still used.

## Agent context

One set of records serves every harness. AGENTS.md routes to references, CLAUDE.md
imports it, and rule files and skills are records with declared edges. A preset
sets up this layout in an agent-configuration repository, and the check follows
each harness's entry file.

## Spec-driven development

Spec Kit writes a spec, a plan, and tasks for each feature. Specs help only while
they stay true. A preset registers them as records, so a task that names a removed
requirement or an undefined term fails the check on the pull request that caused it.

## Workflow contracts

Apply the [typed transformation model](composable-knowledge-goal.md#typed-transformations)
to skills and workflows. A skill's prose and implementation are artifacts
with a declared callable contract. A skill invocation is a separate record
of an execution with its inputs, outputs, effects, outcome, and evidence,
where those facts are modeled. A composition is not simply a list of links:
inclusion, routing, and invocation retain their distinct semantics.

Explore checking a workflow before executing it: whether required artifacts
are available, whether a producer's output contract satisfies its consumer,
whether declared dependencies can be ordered, and whether a substitute
satisfies the same behavioral contract. Independent branches may be scheduled
in parallel only when their dependencies and effects permit it.

Agent invocations can fail, mutate state, and produce nondeterministic results.
Modeling them as effectful transformations does not turn them into pure total
functions or prove their output correct. Validate outputs and retain execution
evidence according to the
[verification boundary](checkable-contracts-evidence-goal.md#strength-of-guarantees).

Ubiq can check the declared workflow graph and contracts without becoming an
agent runtime or memory store. Consumer repositories retain ownership of
their skills, memory, scheduling, and execution; they can import Ubiq's
definitions and checks instead of maintaining duplicate definitions.

This extends the design direction of executable prose. It does not add a
criterion, claim workflow execution is supported, or schedule a new runtime.

## Acceptance evidence

The goal is achieved when:

1. AC1: An agent-configuration repository (AGENTS.md, CLAUDE.md imports, rule files,
   skills, and memory) adopts Ubiq through a preset, and a check fails when any
   harness's entry file reaches an unresolved reference.
2. AC2: A Spec Kit repository adopts Ubiq through a preset that registers specs,
   plans, and tasks as records, and `ubiq check` fails when a plan or task names a
   requirement or term that no longer resolves.
3. AC3: A recorded comparison on the same repositories shows which findings Ubiq
   reports that agent-configuration linkers and spec-driven toolkits do not, and
   the reverse.
