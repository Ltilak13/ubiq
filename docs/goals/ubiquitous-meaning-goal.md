---
name: ubiquitous-meaning-goal
status: active
summary: Terms linked to the code that implements them, and definitions compared by content
criteria:
  AC1:
    assessment: partial
    priority: P3
    support:
      - feature: symbol-records
        implementation:
          path: src/ubiq/symbols.py
          anchor: has no definition in
        check:
          path: tests/test_symbols.py
          anchor: def test_public_symbol_without_record_and_record_without_definition(
    gap: "A symbol record in a module sidecar carries a `term`, and `ubiq check` reports E010 when the record names a symbol its module does not define. A glossary term does not link to a symbol, no language-server or SCIP index finds one, and a `symbol:` ID in another record that names no symbol is not reported. Decision 0014 (#141) answers how a term gives an identifier; it is not built."
    missing_checks: "A test where a glossary term links to a symbol through a language-server or SCIP index, and a test where `ubiq check` reports a term or record link to a symbol ID that does not exist."
  AC2:
    assessment: partial
    priority: P3
    support:
      - feature: symbol-records
        implementation:
          path: src/ubiq/symbols.py
          anchor: has no definition in
        check:
          path: tests/test_symbols.py
          anchor: def test_public_symbol_without_record_and_record_without_definition(
    gap: "Renaming a covered Python symbol without its sidecar record fails `ubiq check` with E010 at the source and the sidecar. The record's `term` is not compared with the symbol name or with a glossary term, so renaming the term without the symbol, or the symbol and its record without the term, passes. Decision 0014 sets the rule (an identifier is its term with spaces replaced by underscores) and is not built."
    missing_checks: "A test that renames a glossary term without its linked symbol, and one that renames a symbol and its record without the term, and expects `ubiq check` to fail and name both locations."
  AC3:
    assessment: deferred
    support: []
    gap: "Not built: no command compares two repositories' definitions, and no hash of a normalized definition and its linked signature exists. It depends on AC1, because the hash needs the term-to-symbol link. To schedule it, add a plan step that builds the comparison after AC1, set a `priority`, and replace this gap with the missing evidence."
---

# Goal: ubiquitous meaning

This goal defines outcomes and acceptance evidence. It does not claim that Ubiq
supports these outcomes today.

## Objective

Ubiquitous language gives each term one definition. Ubiquitous meaning carries
that definition into code: a term, the record that defines it, and the symbol that
implements it share one name, and a definition can be compared across repositories
by what it says, not only by what it is called.

## Link code, do not store it

Code stays in its source files and its toolchain. A symbol index, from a language
server or a SCIP index, finds the symbol that a term names. The record holds the
term and the link, not the code. This narrows the code vocabulary outcome of
[code as records](code-records-goal.md#exploration) to links that a check can follow
without moving code into records.
How a term becomes an identifier is set by
[decision 0014](../decisions/0014-identifier-vocabulary.md), which is not built yet.

## Meaning identity

A definition can have an identity of its own, as a function does in languages
that address code by a hash of its content. Ubiq would hash a term's normalized
definition together with the signature of its linked symbol. Equal names with
different hashes are homonyms, and different names with equal hashes are synonyms.

## Acceptance evidence

The goal is achieved when:

1. AC1: A glossary term links to the code symbol that implements it, found through
   a language-server or SCIP index, and `ubiq check` reports a link to a symbol that
   does not exist.
2. AC2: Renaming a linked symbol without its term, or the term without its symbol,
   fails `ubiq check` and names both locations.
3. AC3: Comparing two repositories reports a term whose definitions differ (a
   homonym) and two terms whose definitions match (synonyms), using a hash of each
   normalized definition and its linked signature.

## Evidence diagrams

Each evidence diagram shows what a criterion tracks and what evidence its
record cites. Refresh these views with `ubiq maps --write`.

<details>
<summary>AC1 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC1 base=fa4fd39d2c66 -->
```mermaid
flowchart TD
  accTitle: Does ubiquitous-meaning-goal meet AC1, and what supports it?
  accDescr {
    AC1 is partial.
    Supported by symbol-records, which cites tests/test_symbols.py test_public_symbol_without_record_and_record_without_definition.
  }
  goal["ubiquitous-meaning-goal"]
  criterion["AC1 (partial)"]
  feature_1["symbol-records"]
  check_1["tests/test_symbols.py#35;def test_public_symbol_without_record_and_record_without_definition("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click feature_1 "../../src/ubiq/features/symbol-records.md"
  click check_1 "../../tests/test_symbols.py#L153"
```

**Open the records**

- [symbol-records](../../src/ubiq/features/symbol-records.md)
- [tests/test_symbols.py#def test_public_symbol_without_record_and_record_without_definition(](../../tests/test_symbols.py#L153)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC2 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC2 base=e43eb811b432 -->
```mermaid
flowchart TD
  accTitle: Does ubiquitous-meaning-goal meet AC2, and what supports it?
  accDescr {
    AC2 is partial.
    Supported by symbol-records, which cites tests/test_symbols.py test_public_symbol_without_record_and_record_without_definition.
  }
  goal["ubiquitous-meaning-goal"]
  criterion["AC2 (partial)"]
  feature_1["symbol-records"]
  check_1["tests/test_symbols.py#35;def test_public_symbol_without_record_and_record_without_definition("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  click feature_1 "../../src/ubiq/features/symbol-records.md"
  click check_1 "../../tests/test_symbols.py#L153"
```

**Open the records**

- [symbol-records](../../src/ubiq/features/symbol-records.md)
- [tests/test_symbols.py#def test_public_symbol_without_record_and_record_without_definition(](../../tests/test_symbols.py#L153)
<!-- /ubiq:map -->

</details>
