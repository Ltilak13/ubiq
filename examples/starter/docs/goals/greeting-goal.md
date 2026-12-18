---
name: greeting-goal
status: active
summary: The outcome this repository owns, stated as criteria that a check can decide
criteria:
  AC1:
    assessment: partial
    support:
      - feature: greeting
        implementation:
          path: src/greeting.py
          anchor: def greet(
        check:
          path: tests/test_greeting.py
          anchor: def test_greet_names_the_person(
    gap: Only the happy path has a test; a blank name is not covered.
    missing_checks: A test that covers a blank name.
---

# Goal: greet a person

Replace this goal with the outcome your repository owns. Each criterion under `criteria`
names one outcome. Support it with a [feature](../features/greeting.md) whose record cites
the test that proves it, and say in `gap` what is still missing while it is `partial`.

## AC1: greet by name

<details>
<summary>AC1 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC1 base=fc710f1c30bf -->
```mermaid
flowchart TD
  accTitle: Does greeting-goal meet AC1, and what supports it?
  accDescr {
    AC1 is partial.
    Supported by greeting, which cites tests/test_greeting.py test_greet_names_the_person.
  }
  goal["greeting-goal"]
  criterion["AC1 (partial)"]
  feature_1["greeting"]
  check_1["tests/test_greeting.py#35;def test_greet_names_the_person("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click feature_1 "../features/greeting.md"
  click check_1 "../../tests/test_greeting.py#L4"
```

**Open the records**

- [greeting](../features/greeting.md)
- [tests/test_greeting.py#def test_greet_names_the_person(](../../tests/test_greeting.py#L4)
<!-- /ubiq:map -->

</details>
