---
name: ubiquitous-meaning-goal
status: proposed
summary: Terms linked to the code that implements them, and definitions compared by content
criteria:
  AC1:
    assessment: unassessed
    priority: P3
    support: []
    gap: "Terms link to records, not to the code symbols that implement them. The code vocabulary question (#141) is open."
  AC2:
    assessment: unassessed
    priority: P3
    support: []
    gap: "A renamed symbol or term leaves the other side stale, and nothing reports it."
  AC3:
    assessment: unassessed
    priority: P3
    support: []
    gap: "Definitions have no identity beyond their names, so two repositories cannot tell a shared name with different meanings from a real match."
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

## Meaning identity

A definition can have an identity of its own, as a function does in languages
that address code by a hash of its content. Ubiq hashes a term's normalized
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
