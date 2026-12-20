---
name: greeting
requires: []
codes: []
config: []
docs: docs/guide.md#greeting
summary: The program greets a person by name.
checks:
  - tests/test_greeting.py:
      - test_greet_names_the_person
---

The feature record says what the program does and cites the test that proves it. Edit the
frontmatter, not a copy of it in prose; [the greeting goal](../goals/greeting-goal.md)
links here for its evidence.
