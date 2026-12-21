---
name: checked-examples-goal
status: active
summary: 'Fenced code examples as records: resolved references, source drift, and run evidence'
criteria:
  AC1:
    assessment: deferred
    support: []
    gap: "Deferred: no plan step builds it. `fences:` checks frontmatter field names and glossary terms in opted-in languages (`tests/test_fences.py`). No check resolves repository paths, commands, or record names inside a shell or code fence, and no step of any plan schedules the reference patterns. To schedule it, add a plan step with a test that a fence declaring a reference pattern reports an unresolved path at its line, and replace this gap."
  AC2:
    assessment: deferred
    support: []
    gap: "Deferred: no plan step builds it. Mermaid blocks fail when stale against `ubiq graph`, but no general mechanism binds a fence to a source file region and reports drift. To schedule it, add a plan step with a test that a fence bound to a source region reports drift when the source changes, and replace this gap. The recorded run of AC5 decides whether it is scheduled."
  AC3:
    assessment: deferred
    support: []
    gap: "Deferred: no plan step builds it. No evidence record type exists for an example run, and the evidence model of the checkable contracts goal (its AC4) is itself deferred. To schedule it, add a plan step with a test that a fence whose content no longer matches its newest evidence is reported, and replace this gap. The recorded run of AC5 decides whether it is scheduled."
  AC4:
    assessment: deferred
    support: []
    gap: "Deferred: no plan step builds it. No query lists the checked examples that use a record, or the examples that a source change affects, and the records it would query (AC1 to AC3) do not exist. To schedule it, add a plan step with a test of the query, and replace this gap."
  AC5:
    assessment: deferred
    support: []
    gap: "Deferred: it measures the dead references that AC1 reports, and AC1 is deferred, so no run can be recorded yet. No measurement exists of how many dead references sit in fenced blocks in a real repository. To schedule it, build AC1, run it on an agent-configuration repository, and record the count with a review."
---

# Goal: checked examples

This goal defines outcomes and acceptance evidence. It does not claim that Ubiq
supports these outcomes today.

## Objective

Code examples in Markdown are the part of the docs that readers and agents copy.
They go stale quietly: a script is renamed, a flag changes, a function moves, and
the example still renders. Ubiq treats a fenced block as a record that has an
identity, references, and evidence, so a change that breaks an example fails the
check on the pull request that caused it.

Ubiq is not an example runner. Doctest, Rust documentation tests,
pytest-codeblocks, cog, and embedme already run or embed examples. Ubiq links
the example to what it names and to the result of the tool that ran it.

## What exists

| Capability | Where | Limit |
| --- | --- | --- |
| Field names and terms in configured fences | `fences:` in [spec](../spec.md#configured-fenced-blocks), [no-code AC4](no-code-spec-goal.md#acceptance-evidence) | Frontmatter fields and glossary terms only |
| Generated block staleness | `src/ubiq/mermaid.py` | Mermaid graphs only |
| Stale generated files and sections | [no-code AC8](no-code-spec-goal.md#acceptance-evidence) | Unassessed |
| Fences excluded from prose scanning | [spec invariants](../spec.md#invariants) | By design, so syntax examples do not trip the linker |

## Layers

Each layer is useful alone. Build them in order and stop when a layer does not
pay for itself.

1. **Static resolution.** A configured fence language declares which tokens are
   references: repository paths, script names, `python -m` modules, CLI
   subcommands, or record names. A reference that does not resolve reports an
   error at its line. Nothing runs.
2. **Source binding.** A fence declares the source it quotes: a file, a line
   range, or an anchor. The check compares a content hash and reports drift
   with both locations. A command can rewrite the fence from the source, which
   follows the generated-section rule in no-code AC8.
3. **Run evidence.** An opted-in fence is run by an external tool in CI or by a
   maintenance command. The result is an evidence record: the fence's content
   hash, the runner and its version, the inputs, the outcome, and the output
   hash. `ubiq check` only compares the evidence with the current fence. It
   never runs the example. A missing result, a failed result, and an
   unsupported runner stay distinct, as the
   [verification boundary](checkable-contracts-evidence-goal.md#strength-of-guarantees)
   requires.
4. **Queries.** People and agents ask for the checked examples that use a
   record, and for the examples that a source change affects. An agent can
   copy a verified example instead of guessing.

## Metadata location

Extra words in a fence info string render on GitHub but not on every renderer.
Prefer configuration by language for layer 1. For layers 2 and 3, allow either an
info-string attribute or an overlay entry keyed by file and fence anchor. Decide
after the first real adoption, not before.

## Scope

In scope: resolution, drift, and evidence freshness for fenced examples, plus
queries over those records.

Out of scope: running examples inside `ubiq check`, sandboxing, network access,
and output comparison rules. External runners own those. Ubiq records what they
report.

Not claimed: a passing example run proves the example is correct for other
inputs or environments.

## Ownership

[Adding work](../agents/add-work.md) adds a goal only when no goal owns the
outcome. Neighboring goals own parts of the mechanism, not this outcome:

- [No-code specs](no-code-spec-goal.md) checks frontmatter fields and terms in
  configured fences (AC4) and stale generated output (AC8). Its outcome is
  records that are the spec. A quoted shell command or code sample is not a spec.
- [Executable prose](executable-prose-goal.md) is done. It links references in
  prose, and fences stay excluded from prose scanning.
- [Checkable contracts and evidence](checkable-contracts-evidence-goal.md) owns
  evidence freshness in general (AC4) and is deferred. AC3 here applies that
  model to one record type and waits for it.

This goal owns the fenced example as a record. It reuses the fence
configuration from no-code specs and the evidence model from checkable
contracts, and it does not define a second version of either.

## Acceptance evidence

The goal is achieved when:

1. AC1: A configured fence language declares reference patterns, and `ubiq check` reports an unresolved path, command, or record name at its line in the fence.
2. AC2: A fence that declares a source region reports drift when the source changes, and a command rewrites the fence from that source.
3. AC3: An external runner's result for a fence is stored as an evidence record, and `ubiq check` reports a fence whose content no longer matches its newest evidence, or whose evidence shows a failure.
4. AC4: A query lists the checked examples that use a given record, and the examples that a given source change affects.
5. AC5: A recorded run of AC1 on an agent-configuration repository reports the dead references in its fenced blocks, and the count decides whether AC2 and AC3 are scheduled.
