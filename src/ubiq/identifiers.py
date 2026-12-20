"""Check that a public symbol's name is the identifier its record's term gives.

[Decision 0014](docs/decisions/0014-identifier-vocabulary.md) derives an identifier from a term:
each space becomes an underscore, and a member follows its parent's identifier and a dot. Only
public names are checked. `identifier_diagnostics` reports E025 for a name that differs, W034 for
a term that is an alias, and one W033 for the words that no glossary term contains.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from .base import Diagnostic
from .records import normalize

if TYPE_CHECKING:
    from .index import Index
    from .records import Glossary
    from .symbols import Symbol, SymbolRegistry


def identifier(term: str) -> str | None:
    """The identifier of `term`, or None when the term names no symbol.

    A term names a symbol when it is words of letters and digits, one space apart, and
    does not start with a digit."""
    words = term.split(" ")
    if term[:1].isdigit() or not all(word.isalnum() for word in words):
        return None
    return "_".join(words)


def _words(name: str) -> list[str]:
    return [word for word in re.split(r"[._]+", name) if word]


def _vocabulary(glossary: Glossary) -> set[str]:
    """The lowercased words of the canonical glossary terms; an alias is not approved."""
    return {word.casefold() for term in glossary.terms for word in re.split(r"[^\w]+", term.term) if word}


def _expected(record: Symbol, terms: dict[str, str]) -> tuple[str | None, str]:
    """The identifier the record's term gives, and why it names none when it gives None."""
    parent, dot, _ = record.name.rpartition(".")
    if not dot:
        return identifier(record.term), "names no symbol"
    parent_term = terms.get(parent)
    if parent_term is None:
        return None, f"has no record for its parent {parent}"
    own = record.term.removeprefix(parent_term + " ")
    if own == record.term:
        return None, f"does not start with its parent's term {parent_term!r}"
    head, tail = identifier(parent_term), identifier(own)
    return (f"{head}.{tail}" if head and tail else None), "names no symbol"


def identifier_diagnostics(index: Index, registry: SymbolRegistry, glossary: Glossary) -> list[Diagnostic]:
    """E025, W034, and the W033 summary for the public symbols of `registry`."""
    diagnostics: list[Diagnostic] = []
    terms = {f"{record.module}:{record.name}": record.term for record in registry.records}
    vocabulary = _vocabulary(glossary)
    missing: dict[str, str] = {}  # casefolded word -> its first spelling
    for record in registry.records:
        if not record.term or any(part.startswith("_") for part in record.name.split(".")):
            continue  # a private name is not checked, and the schema reports a record without a term
        siblings = {name.partition(":")[2]: term for name, term in terms.items()
                    if name.partition(":")[0] == str(record.module)}
        expected, reason = _expected(record, siblings)
        if expected != record.name:
            detail = (f"its term {record.term!r} {reason}" if expected is None
                      else f"its term {record.term!r} gives {expected}")
            diagnostics.append(Diagnostic("E025", f"Public symbol {record.name} is not named by its term: {detail}",
                                          record.record, record.line))
        for word in _words(record.name):
            if word.casefold() not in vocabulary:
                missing.setdefault(word.casefold(), word)
        claims = glossary.by_name.get(normalize(record.term), [])
        canonical = [term.term for term in claims if normalize(term.term) != normalize(record.term)]
        if canonical:
            diagnostics.append(Diagnostic("W034", f"The term {record.term!r} of {record.name} is an alias of "
                                          f"{canonical[0]!r}; use the canonical term", record.record, record.line))
    if missing:
        count = f"{len(missing)} word{'s' * (len(missing) != 1)}"
        diagnostics.append(Diagnostic(
            "W033", f"{count} in public identifiers occur in no glossary term: {', '.join(missing[word] for word in sorted(missing))}",
            index.config.root / "ubiq.yaml"))
    return diagnostics
