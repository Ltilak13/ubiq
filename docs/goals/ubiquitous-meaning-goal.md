---
name: ubiquitous-meaning-goal
status: active
summary: Terms linked to the code that implements them, and definitions compared by content
criteria:
  AC1:
    assessment: partial
    priority: P2
    support:
      - feature: symbol-records
        implementation:
          path: src/ubiq/symbols.py
          anchor: has no definition in
        check:
          path: tests/test_symbols.py
          anchor: def test_public_symbol_without_record_and_record_without_definition(
    gap: "A symbol record in a module sidecar carries a `term`, and `ubiq check` reports E010 when the record names a symbol its module does not define. A glossary term does not link to a symbol, no language-server or SCIP index finds one, and a `symbol:` ID in another record that names no symbol is not reported. Decision 0014 (#141) answers how a term gives an identifier, and `ubiq check` enforces it between a symbol record's term and its symbol name (AC2); it links no glossary term to a symbol."
    missing_checks: "A test where a glossary term links to a symbol through a language-server or SCIP index, and a test where `ubiq check` reports a term or record link to a symbol ID that does not exist."
  AC2:
    assessment: partial
    priority: P2
    support:
      - feature: symbol-records
        implementation:
          path: src/ubiq/symbols.py
          anchor: has no definition in
        check:
          path: tests/test_symbols.py
          anchor: def test_public_symbol_without_record_and_record_without_definition(
      - feature: symbol-records
        implementation:
          path: src/ubiq/identifiers.py
          anchor: def identifier_diagnostics(
        check:
          path: tests/test_identifiers.py
          anchor: def test_a_public_name_that_differs_from_its_terms_identifier_is_an_error(
    gap: "Renaming a covered Python symbol without its sidecar record fails `ubiq check` with E010 at the source and the sidecar. Renaming the term without the symbol, or the symbol and its record key without the term, fails with E025 (decision 0014: the identifier is the term with spaces replaced by underscores), reported at the sidecar record only, so the source location is not named. Not built: a glossary term does not link to a symbol, so renaming a glossary term, or a symbol-record term to another glossary term, is not compared with the symbol; no language-server or SCIP index is read."
    missing_checks: "A test that renames a glossary term without its linked symbol, and expects `ubiq check` to fail and name both locations; the E025 report names the sidecar record, not the symbol's source line."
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
[decision 0014](../decisions/0014-identifier-vocabulary.md), which `ubiq check` enforces for the
terms of symbol records (E025, W033, and W034).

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
  click check_1 "../../tests/test_symbols.py#L156"
```

**Open the records**

- [symbol-records](../../src/ubiq/features/symbol-records.md)
- [tests/test_symbols.py#def test_public_symbol_without_record_and_record_without_definition(](../../tests/test_symbols.py#L156)
<!-- /ubiq:map -->

</details>

<details>
<summary>AC2 evidence diagram</summary>

<!-- ubiq:map preset=criterion-evidence key=AC2 base=df91b96b8370 -->
```mermaid
flowchart TD
  accTitle: Does ubiquitous-meaning-goal meet AC2, and what supports it?
  accDescr {
    AC2 is partial.
    Supported by symbol-records, which cites tests/test_symbols.py test_public_symbol_without_record_and_record_without_definition.
    Supported by symbol-records, which cites tests/test_identifiers.py test_a_public_name_that_differs_from_its_terms_identifier_is_an_error.
  }
  goal["ubiquitous-meaning-goal"]
  criterion["AC2 (partial)"]
  feature_1["symbol-records"]
  check_1["tests/test_symbols.py#35;def test_public_symbol_without_record_and_record_without_definition("]
  check_2["tests/test_identifiers.py#35;def test_a_public_name_that_differs_from_its_terms_identifier_is_an_error("]
  goal -->|criterion| criterion
  criterion -->|supported by| feature_1
  feature_1 -->|cites| check_1
  feature_1 -->|cites| check_2
  click feature_1 "../../src/ubiq/features/symbol-records.md"
  click check_1 "../../tests/test_symbols.py#L156"
  click check_2 "../../tests/test_identifiers.py#L61"
```

**Open the records**

- [symbol-records](../../src/ubiq/features/symbol-records.md)
- [tests/test_symbols.py#def test_public_symbol_without_record_and_record_without_definition(](../../tests/test_symbols.py#L156)
- [tests/test_identifiers.py#def test_a_public_name_that_differs_from_its_terms_identifier_is_an_error(](../../tests/test_identifiers.py#L61)
<!-- /ubiq:map -->

</details>
