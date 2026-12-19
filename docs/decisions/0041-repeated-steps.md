---
name: repeated-steps
question: 113
status: proposed
closes: false
accept_on_merge: true
decided: 2026-12-18
by: proposed in a Claude Code session on 2026-12-18, for step repeated-steps-decision of plan no-code-dogfood
built: false
options: [leave repeated setup to review, report it in the overlap report, report it in ubiq check as a warning, add a separate command]
outcome:
  - "`ubiq check` reports a new warning, `repeated-steps`, when every scenario in a scope starts with the same context steps. The fix is to move those steps to the scope's `Background`. The code number is assigned when the rule is built, because open pull requests already claim the next free one."
  - "A scope is a feature, including the scenarios inside its rules, or a single rule. The check reports at the outermost scope where the steps repeat, so one repetition gives one warning. When any rule of a feature has its own `Background`, the feature is not a scope, because a feature `Background` runs before the rule `Background` and would change the order of the steps; each rule is checked on its own."
  - "The shared steps are the longest run at the start of every scenario in which each step is a context step: `Given`, or an `And` or `But` that follows one. Two steps are the same when their keyword type, text, doc string, and data table are the same. In a scenario outline, a step with an `<placeholder>` ends the run, because a `Background` cannot use example values."
  - "A scope needs two or more scenarios. A scenario outline counts as one scenario."
  - "The warning is reported at the first shared step of the first scenario, and names the number of steps and scenarios."
  - "The check reads `.feature` files and `gherkin` fences in the Markdown files that `docs:` selects. The fences of one Markdown file are joined in order into one feature, and each step keeps the line of the Markdown file it came from. It runs whether or not `sync:` is set, and it loads the parser only for a file that has Gherkin. Without the `gherkin` extra, it reports nothing."
  - "The warning has no severity setting, because `ubiq.yaml` sets severity per reference kind and not per code."
---

# Report setup steps that every scenario repeats

## The question

A Markdown spec keeps its scenarios in `gherkin` fences, and each scenario builds what it
needs with `Given` steps. When every scenario starts with the same steps, the shared setup is
written once per scenario. A reader has to compare each copy to find what makes the scenario
different, and a change to the setup must be made in every copy. In an open stack, the README
membership spec of [pull request 801](https://github.com/Ltilak13/ubiq/pull/801) started all six
of its scenarios with the same `ubiq.yaml`, and no check reported it.
[Pull request 904](https://github.com/Ltilak13/ubiq/pull/904) removes that setup by hand.
Gherkin has a construct for this: a `Background` holds the context steps that run before every
scenario of a feature or rule.

## Options

- **Leave repeated setup to review.** Nothing changes. A reviewer sees the repetition only if
  they compare the scenarios, and nothing stops a new scenario from adding another copy.
- **Report it in the overlap report.** The overlap report finds near-duplicate prose and never
  fails a run. A repeated step is an exact match with one fix, so an advisory list that people
  must remember to read is the wrong place for it.
- **Report it in `ubiq check` as a warning.** This is the outcome. People and CI already run
  `ubiq check`, and a warning there appears where they already look.
- **Add a separate command.** A command for one rule only helps people who know it exists. It
  adds to the commands a new user must learn, which
  [proposed decision 0035](https://github.com/Ltilak13/ubiq/pull/851) tries to reduce.

## What changes

Today `ubiq check` parses Gherkin only in the `.feature` file beside a goal, feature, or plan
record, and only when `sync:` is set ([build.py](../../src/ubiq/build.py)). The `fences:`
settings match field names in a fence but do not parse it. So the build adds a reader:

- It finds the `.feature` files and the Markdown files with `gherkin` fences that `docs:`
  selects.
- It joins the fences of one Markdown file into one feature, as the spec binding of pull
  request 801 does, and maps each step back to its Markdown line.
- It parses each feature with the parser that [scenarios.py](../../src/ubiq/scenarios.py)
  already loads.

The rule then compares the scenarios of each scope:

```text
docs/specs/example.md:24: warning repeated-steps: all 6 scenarios of "README membership" start with the same 1 step; move it to a Background
```

The `codes.py` registry gets the entry, and the diagnostics table in `docs/spec.md` is
regenerated from it. Tests cover a shared first step, scenarios that differ, a shared `When`
step, an outline step with a placeholder, a rule with its own `Background`, and fences in
Markdown.

## What this does not settle

- **Steps repeated by most, but not all, scenarios.** A `Background` runs before every
  scenario, so the check reports only steps that every scenario shares. A partial match has no
  mechanical fix.
- **A `ubiq.yaml` that restates the defaults.** Setting a key to its default value is a
  different repetition, in configuration and not in scenarios. A separate decision can add a
  warning for it.
- **A severity setting per code.** A repository cannot turn this warning off. A setting that
  changes the severity of one code would apply to every code, so it needs its own decision.
- **Repeated steps at the end of scenarios.** Gherkin has no construct for shared final steps,
  so there is nothing to move them to.
