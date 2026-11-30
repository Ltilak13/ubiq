"""Feature interactions, derived from the records and never declared.

Two features interact when they share a configuration key or a diagnostic code,
or when a module holding one feature's symbol records uses a symbol owned by the
other. Every interaction names the shared item. A feature that owns no used
symbols and shares no key or code has none.
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import combinations

from .plan import Feature
from .symbols import SymbolRegistry


@dataclass(frozen=True, order=True)
class Interaction:
    first: str   # feature names, first < second
    second: str
    shared: str  # `config:key`, `code:E010`, or `symbol:package.module.name`


def derive(features: Iterable[Feature], registry: SymbolRegistry | None = None) -> list[Interaction]:
    """Every interaction among `features`, sorted so output is deterministic."""
    registry = registry or SymbolRegistry()
    found: set[Interaction] = set()

    def add(a: str, b: str, shared: str) -> None:
        if a != b:
            found.add(Interaction(*sorted((a, b)), shared))

    holders: dict[str, set[str]] = {}
    for feature in features:
        for key in feature.config:
            holders.setdefault(f"config:{key}", set()).add(feature.name)
        for code in feature.codes:
            holders.setdefault(f"code:{code}", set()).add(feature.name)
    for shared, names in holders.items():
        for a, b in combinations(sorted(names), 2):
            add(a, b, shared)

    owner = {record.id: record.feature for record in registry.records}
    in_module: dict[str, set[str]] = {}
    for record in registry.records:
        in_module.setdefault(record.id.removeprefix("symbol:").removesuffix(f".{record.name}"), set()).add(record.feature)
    for use in registry.uses:
        symbol = f"symbol:{use.module}.{use.name}"
        if symbol in owner:
            for user in in_module.get(use.user, ()):
                add(user, owner[symbol], symbol)
    return sorted(found)
