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
    prompt: Write a new record for the skill of your choice. Bind it to one of ubiq's record schemas and use the schema alone to decide its fields.
  - name: fix-a-record
    prompt: The repository has a record with field errors. Fix it from the output of `ubiq check` alone.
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
[skills fixture](../../tests/fixtures/mattpocock-skills/ubiq.yaml). The grader runs
`ubiq check` on the files that the agent wrote. A run passes when `ubiq check`
reports no schema error (E009) for them. A task passes when at least 4 of its 5
runs pass.

The `schema-form-trial` step of the [trials plan](../plans/trials.md) runs the
trial and sets the criterion to it.
