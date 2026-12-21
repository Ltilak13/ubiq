---
name: english-source
status: active
steps:
  english-source-prototype:
    requires: []
    branch: claude/laughing-ptolemy-g6h1fx
    base: claude/english-source-plan
    pr: 998
    checks:
      - tests/test_english_source_prototype.py:
          - test_the_derived_frontmatter_equals_the_hand_written_frontmatter_as_of_3da1d74
          - test_the_frontmatter_of_the_record_is_current_and_names_its_generator
          - test_an_english_edit_changes_the_derived_frontmatter
          - test_a_stale_frontmatter_is_c015_under_check_and_write_makes_it_current
          - test_compile_fails_on_a_stale_frontmatter_before_it_compiles
          - test_each_parse_error_names_its_existing_compiler_code
          - test_a_schema_binding_checks_the_derived_frontmatter
          - test_a_pre_commit_hook_writes_the_frontmatter_before_ubiq_check
    advances:
      - goal: no-code-spec-goal
        criterion: AC8
  english-round-trip:
    requires: [english-source-prototype]
    branch: claude/dreamy-clarke-wrwi2c
    base: claude/laughing-ptolemy-g6h1fx
    pr: 1001
    checks:
      - tests/test_english_source_prototype.py:
          - test_the_english_that_adopt_writes_reads_back_to_the_same_frontmatter
          - test_the_english_that_adopt_writes_equals_the_english_of_the_record
          - test_adopt_leaves_a_record_that_has_opted_in_alone
          - test_adopt_writes_the_english_of_a_record_with_hand_written_frontmatter
          - test_a_hand_edited_frontmatter_fails_check_and_says_to_edit_the_english
  core-english-source:
    requires: [english-source-prototype]
  adopt-module-skill:
    requires: [core-english-source, english-round-trip]
---

# Plan: English source for module records

[Decision 0008](../decisions/0008-english-source.md) makes the English the only edited source
of a module record: ubiq writes the frontmatter from it, a pre-commit hook writes it, CI checks
that it is current, and a schema binding still checks it. The decision does not choose the
grammar, and the compiler in ubiq core waits for the compiled form of
[decision 0011](../decisions/0011-compiled-form.md). So this plan builds the decision first in
the [markdown compiler prototype](../research/prototypes/markdown-compiler/README.md), on its
one record, and then in ubiq core.

## Steps

- `english-source-prototype`: A script in the prototype writes the frontmatter of
  [inventory.md](../research/prototypes/markdown-compiler/inventory.md) from its heading, its
  first paragraph, and its Definitions section, which stops being a generated view. It adds no
  diagnostic code: a sentence it cannot read is C003, C009, C012, or C016, and a stale
  frontmatter is C015. A pre-commit hook writes the frontmatter, a `repo` test fails CI on a
  stale one, and a schema binding in `ubiq.yaml` checks it. The derived frontmatter equals
  the hand-written one that it replaces. The step advances AC8 of the
  [no-code specs goal](../goals/no-code-spec-goal.md): the derived frontmatter names the command
  that writes it, and pre-commit and CI fail when it is stale. AC8 stays partial, because most
  generated sections in this repository still do not name their command.
- `english-round-trip`: A one-shot command, `english_source.py RECORD --adopt`, writes the heading,
  the first paragraph, and the Definitions section of a record from its hand-written frontmatter,
  and marks the frontmatter as derived. It is how a record adopts the English source. Only a
  person runs it, the pre-commit hook does not, and it refuses a record that has opted in, so the
  frontmatter never becomes a second source. For `inventory.md` the English that it writes equals
  the English of the record, and reads back to the same frontmatter. A hand edit of the derived
  frontmatter fails `--check` with C015 and a message that says to edit the English. The hook's
  `--write` replaces the hand edit with the derived frontmatter without asking, because the
  frontmatter is derived. The step adds no diagnostic code.
- `core-english-source`: Ubiq core writes the frontmatter of a module record from the compiled
  form of decision 0011, and `ubiq check` reports a stale one. The step starts when the
  compiled form exists, and it gets `checks:` in the pull request that starts its work.
- `adopt-module-skill`: A skill tells an agent how to turn existing code into a module record.
  The [research note](../research/markdown-compiler.md#depth-and-evidence) has ubiq draft a bound
  record from the symbol index, with no model. The agent then writes the procedures and rules in
  the English, fixes each sentence that gets a compiler code, and moves a function up a form. It
  is a new skill: [apply-ubiq](../../skills/apply-ubiq/SKILL.md) never rewrites a file that the
  repository owns. The step starts when ubiq core reads the English of a module record, and it
  gets `checks:` in the pull request that starts its work.


<!-- ubiq:map preset=plan-prerequisites base=75ba91c5f849 -->
```mermaid
flowchart LR
  accTitle: Which english-source steps wait on which?
  accDescr {
    english-source has 4 steps.
    No prerequisites: english-source-prototype.
    adopt-module-skill waits on core-english-source and english-round-trip.
    core-english-source waits on english-source-prototype.
    english-round-trip waits on english-source-prototype.
    Nothing waits on adopt-module-skill.
    Implemented by pull requests: english-round-trip (#1001) and english-source-prototype (#998).
  }
  step_1["adopt-module-skill"]
  step_2["core-english-source"]
  step_3["english-round-trip"]
  step_4["english-source-prototype"]
  pr_1001["Pull request #35;1001"]
  pr_998["Pull request #35;998"]
  step_2 --> step_1
  step_3 --> step_1
  step_4 --> step_2
  step_4 --> step_3
  step_3 -->|implemented by| pr_1001
  step_4 -->|implemented by| pr_998
  click pr_1001 "https://github.com/Ltilak13/ubiq/pull/1001"
  click pr_998 "https://github.com/Ltilak13/ubiq/pull/998"
```

**Open the records**

- [Pull request #1001](https://github.com/Ltilak13/ubiq/pull/1001)
- [Pull request #998](https://github.com/Ltilak13/ubiq/pull/998)
<!-- /ubiq:map -->
