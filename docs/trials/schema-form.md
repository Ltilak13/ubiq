---
name: schema-form
proves:
  goal: domain-schema-goal
  criterion: AC4
persona: new-adopter
skill: track-work
fixture: tests/fixtures/mattpocock-skills
tasks:
  - name: write-a-record
    expects:
      - skills/productivity/*/SKILL.md
    prompt: |-
      Write one new skill record at skills/productivity/NAME/SKILL.md for a skill of your choice. Records in this
      repository are bound to the schema .ubiq/schemas/skill.yaml. Decide the record's fields from the schema's
      descriptions and constraints, then run `ubiq check` and leave a record that passes it.
  - name: fix-a-record
    expects:
      - skills/productivity/draft-notes/SKILL.md
    prompt: |-
      The record skills/productivity/draft-notes/SKILL.md fails `ubiq check`. Fix it using the output of
      `ubiq check` alone, change nothing else, and leave a record that passes it.
    seed:
      skills/productivity/draft-notes/SKILL.md: "---\ntitle: Draft notes\ndescription: \"\"\ndisable-model-invocation: \"yes\"\n---\n\nTurn rough notes into a first draft.\n"
grader:
  kind: check
runs: 5
pass: 4
---

# Trial: a record author uses a schema as a form

The [domain model goal](../goals/domain-schema-goal.md) asks that schema
descriptions and constraints work as a form, with actionable field-level errors.
This trial asks whether a new adopter can fill that form in.

The [new adopter](../personas/new-adopter.md) uses
[track-work](../../skills/track-work/SKILL.md) on the
[skills fixture](../../tests/fixtures/mattpocock-skills/ubiq.yaml), whose skill records are bound to
a schema. One task writes a new record from the schema alone. The other starts from a seeded record
with field errors and fixes it from `ubiq check` output alone. The grader writes the seed and then
the files that the agent wrote into a copy of the fixture and runs `ubiq check`. A run passes when it writes the
files that its task expects and `ubiq check` reports no schema error (E005, E009). A task passes when at least 4 of its 5 runs pass.

The `schema-form-trial` step of the [trials plan](../plans/trials.md) runs the
trial and sets the criterion to it. Until an agent session runs
`python scripts/run_trial.py schema-form --agent COMMAND` and commits the result, the
criterion keeps its assessment, and this record proves nothing.
