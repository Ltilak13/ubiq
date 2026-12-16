---
name: frontmatter-query
proves:
  goal: domain-schema-goal
  criterion: AC6
persona: query-adopter
skill: apply-ubiq
fixture: tests/fixtures/mattpocock-skills
tasks:
  - name: answer-questions
    prompt: |-
      The skill records of this repository are bound to a schema, and `ubiq query --kind skill --json` returns each one
      with its frontmatter. Answer the questions below with `ubiq query` alone, and do not open any Markdown body.
      Write `answers.json` in the current directory as {"answers": {QUESTION: ANSWER}}, with each question
      exactly as written here as a key, an answer as text, and the list question's answer as a list of names.

      - What is the description of the skill grill-me?
      - What is the description of the skill triage?
      - Does the skill tdd disable model invocation? Answer yes or no.
      - Does the skill wayfinder disable model invocation? Answer yes or no.
      - How many skills disable model invocation?
      - Which folder under skills/ holds the skill setup-pre-commit?
      - How many skills are in the folder skills/productivity?
      - Which skills declare an argument-hint? Answer with a list of their names.
      - What is the argument-hint of the skill teach?
      - Who is the author in the credits metadata of the skill pr?
grader:
  kind: key
  key: docs/trials/frontmatter-query.key.json
  rate: 0.8
runs: 5
pass: 4
---

# Trial: queries answer from frontmatter

The [domain model goal](../goals/domain-schema-goal.md) asks that representative queries show
frontmatter holding most agreed facts about each file, without reparsing the Markdown body. This trial
asks whether a new adopter can get those facts from `ubiq query` alone.

The [query adopter](../personas/query-adopter.md) uses
[apply-ubiq](../../skills/apply-ubiq/SKILL.md) on the
[skills fixture](../../tests/fixtures/mattpocock-skills/ubiq.yaml), whose skill records are bound to a schema
with `records: skill`, so `ubiq query --kind skill` returns each skill file as one record
([decision 0031](../decisions/0031-frontmatter-query-fixture.md)). One task asks ten questions. The
[key](frontmatter-query.key.json) holds the agreed facts: a field of a named skill, a count over a field, the
folder that holds a skill, and a list of the skills that declare a field. A run passes when at least 0.8 of its
answers equal the key's, and the trial passes when at least 4 of its 5 runs pass. The key is outside the fixture,
so the agent never sees it, and a test recomputes each answer from the fixture.

The `frontmatter-query-trial` step of the [trials plan](../plans/trials.md) adds this record. Until an agent
session runs `python scripts/run_trial.py frontmatter-query --agent COMMAND` and commits the result, the
criterion keeps its assessment, and this record proves nothing.
