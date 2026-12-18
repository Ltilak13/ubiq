---
name: repeated-steps
question: 113
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-18
by: proposed in a Claude Code session on 2026-12-18, for step repeated-steps of plan no-code-dogfood
built: false
options: [leave repeated setup to review, report it in the overlap report, report it in ubiq check as a warning, add a separate command]
outcome:
  - "`ubiq check` reports W029 when every scenario of a feature, or of a rule, starts with the same steps. The fix is to move those steps to a `Background`."
  - "Two steps are the same when their text, doc string, and data table are the same. The keyword is ignored, so `Given` and `And` match, because Gherkin treats them alike."
  - "W029 needs two or more scenarios. A scenario outline counts as one scenario. Steps already in a `Background` are not compared."
  - "W029 is reported once, at the first repeated step of the first scenario, and names the steps and the number of scenarios that repeat them."
  - "W029 applies wherever `ubiq check` already reads Gherkin: `.feature` files and `gherkin` fences in Markdown. It uses the same parser, so it needs the `gherkin` extra and adds no dependency."
  - "W029 is a warning by default. A repository can change its severity with the `references:` settings, as for other codes."
---

# Report setup steps that every scenario repeats

## The question

A Markdown spec keeps its scenarios in `gherkin` fences, and each scenario builds what it
needs with `Given` steps. When every scenario starts with the same steps, the shared setup is
written once per scenario. A reader has to compare each copy to find what makes the scenario
different, and a change to the setup must be made in every copy. The README membership spec
of [pull request 801](https://github.com/Ltilak13/ubiq/pull/801) started all six of its
scenarios with the same `ubiq.yaml`, and no check reported it.
[Pull request 904](https://github.com/Ltilak13/ubiq/pull/904) removed that setup by hand.
Gherkin has a construct for this: a `Background` holds the steps that run before every
scenario of a feature or rule.

## Options

- **Leave repeated setup to review.** Nothing changes. A reviewer sees the repetition only if
  they compare the scenarios, and nothing stops a new scenario from adding another copy.
- **Report it in the overlap report.** The overlap report finds near-duplicate prose and never
  fails a run. A repeated step is an exact match with one fix, so an advisory list that people
  must remember to read is the wrong place for it.
- **Report it in `ubiq check` as a warning.** This is the outcome. People and CI already run
  `ubiq check`, it already parses Gherkin in `.feature` files and Markdown fences, and a
  warning's severity is already configurable.
- **Add a separate command.** A command for one rule only helps people who know it exists. It
  adds to the commands a new user must learn, which
  [proposed decision 0035](https://github.com/Ltilak13/ubiq/pull/851) tries to reduce.

## What changes

The check compares the steps at the start of each scenario of a feature, and of each rule
inside it. If the longest run of steps that starts every scenario is not empty, it reports W029:

```text
docs/specs/example.md:24: W029 every scenario of "README membership" starts with the same 1 step (6 scenarios); move it to a Background
```

The `codes.py` registry gets the entry, and the diagnostics table in `docs/spec.md` is
regenerated from it. A test builds a feature whose scenarios share a first step and expects
W029, and builds one where a single scenario differs and expects none.

## What this does not settle

- **Steps repeated by most, but not all, scenarios.** A `Background` runs before every
  scenario, so W029 reports only steps that every scenario shares. A partial match has no
  mechanical fix.
- **A `ubiq.yaml` that restates the defaults.** Setting a key to its default value is a
  different repetition, in configuration and not in scenarios. A separate decision can add a
  warning for it.
- **Repeated steps at the end of scenarios.** Gherkin has no construct for shared final steps,
  so there is nothing to move them to.
