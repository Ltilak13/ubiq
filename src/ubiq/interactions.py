"""Feature interactions derived from records (`ubiq graph --kind interacts`).

No record declares an interaction ([decision 0004](../../docs/decisions/0004-feature-interactions.md)).
Two feature records interact when:

- a symbol one feature owns uses a symbol the other owns (symbol records' `feature`),
- they list the same `config` key, or one lists a key nested under the other's,
- they list the same diagnostic code in `codes`.

Feature records are the glossary records in the `feature` namespace, the one a
symbol record's `feature` field names. An interaction has no direction, so each
edge runs from the alphabetically first feature, and its reason names what is
shared. A walk from a feature shows every edge that touches it.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from . import xref
from .base import LoadError
from .graph import Edge
from .records import Glossary, Term, normalize
from .schemas import read_frontmatter
from .symbols import SymbolRegistry

if TYPE_CHECKING:
    from .index import Index

KIND = "interacts"
FEATURE_NS = "feature"


@dataclass(frozen=True)
class FeatureFacts:
    """What a feature record lists that another feature may share."""
    term: Term
    codes: tuple[str, ...] = ()
    config: tuple[str, ...] = ()
    lines: Mapping[str, int] | None = None  # field -> line of the field in the record
    name: str = ""  # the record's `name`, as written
    requires: tuple[str, ...] = ()
    checks: tuple[str, ...] = ()
    scenario: bool = False
    conflicts: tuple[str, ...] = ()  # `conflicts_with`, as written


def _strings(value: object) -> tuple[str, ...]:
    return tuple(v for v in value if isinstance(v, str)) if isinstance(value, list) else ()


def feature_facts(glossary: Glossary, index: Index | None = None) -> dict[str, FeatureFacts]:
    """The local feature records by normalized name, read through `index`."""
    facts: dict[str, FeatureFacts] = {}
    for term in glossary.terms:
        if term.ns != FEATURE_NS or term.anchor or term.repository:
            continue
        try:
            meta, frontmatter = read_frontmatter(term.file, index)
        except LoadError:
            continue  # an unreadable record is already E005
        lines = {key: xref.line_of(frontmatter, (key,)) for key in ("codes", "config", "conflicts_with")}
        name = meta.get("name")
        facts[normalize(term.term)] = FeatureFacts(
            term, _strings(meta.get("codes")), _strings(meta.get("config")), lines,
            name if isinstance(name, str) else term.term, _strings(meta.get("requires")),
            _strings(meta.get("checks")), meta.get("scenario") is True,
            _strings(meta.get("conflicts_with")))
    return facts


def _nested(a: str, b: str) -> str | None:
    """The shared key when `a` and `b` are equal or one is nested under the other."""
    if a == b or b.startswith(a + "."):
        return a
    if a.startswith(b + "."):
        return b
    return None


def _edge(a: FeatureFacts, b: FeatureFacts, reason: str, file: Path, line: int) -> Edge:
    first, second = sorted((a, b), key=lambda f: f.term.qualified)
    return Edge(KIND, first.term, second.term, file, line, reason=reason)


def derive(facts: Mapping[str, FeatureFacts], symbols: SymbolRegistry) -> list[Edge]:
    """Interaction edges, one per pair of features and shared item, sorted."""
    found: dict[tuple[str, str, str], Edge] = {}

    def add(edge: Edge) -> None:
        found.setdefault((edge.source.qualified, edge.target.qualified, edge.reason), edge)

    owner = {record.id: facts.get(normalize(record.feature)) for record in symbols.records}
    for use in symbols.uses:
        user, used = owner.get(use.source), owner.get(use.target)
        if user is not None and used is not None and user is not used:
            target = use.target.removeprefix("symbol:")
            add(_edge(user, used, f"symbol {target}", use.file, use.line))
    ordered = sorted(facts.values(), key=lambda f: f.term.qualified)
    for i, a in enumerate(ordered):
        for b in ordered[i + 1:]:
            for code in sorted(set(a.codes) & set(b.codes)):
                add(_edge(a, b, f"code {code}", a.term.file, (a.lines or {}).get("codes", 0)))
            for key in sorted({k for x in a.config for y in b.config if (k := _nested(x, y))}):
                add(_edge(a, b, f"config {key}", a.term.file, (a.lines or {}).get("config", 0)))
    return sorted(found.values(), key=lambda e: (e.source.qualified, e.target.qualified, e.reason))


def touching(edges: Iterable[Edge], start: Term, callers: bool) -> list[Edge]:
    """`edges` that touch `start`, turned so a walk from `start` reaches them."""
    out = []
    for e in edges:
        if e.source is not start and e.target is not start:
            continue
        away = e.source is start
        if away == callers:
            e = Edge(e.kind, e.target, e.source, e.file, e.line, e.name, e.reason)
        out.append(e)
    return out
