"""Breakage per feature (`ubiq impact --features`): breaking contract changes and failing scenarios.

A symbol record declares its contract in its sidecar: `params`, `result`, and `errors`
(decision 0003). Comparing each symbol's contract in the baseline with the head finds the
changes that break a caller. A results file (`--results`) names the scenarios and cited tests
that failed. Each finding is reported under the feature that owns the symbol or the scenario,
and under the features that depend on it (feature_impact.dependents). See "Feature breakage"
in docs/spec.md.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import proof
from . import scenarios as gherkin
from .base import LoadError
from .feature_impact import Hop
from .interactions import FEATURE_NS, FeatureFacts
from .records import normalize
from .schemas import read_frontmatter
from .symbols import SymbolRegistry

if TYPE_CHECKING:
    from .index import Index

Dependents = Callable[[str], list[tuple[str, list[Hop]]]]
Contract = tuple[str, Mapping[str, Any]]  # the owning feature, and the sidecar entry
_IGNORED = frozenset({"x-python-default", "description"})  # a default or a note does not change what a caller may pass


@dataclass(frozen=True)
class Breaking:
    """One change that breaks a caller of a symbol, under the feature that owns the symbol."""
    feature: str  # qualified record
    symbol: str  # the symbol id without `symbol:`
    change: str  # removed-symbol, removed-parameter, added-required-parameter, ...
    detail: str  # the parameter or error, or ""
    dependents: tuple[tuple[str, tuple[Hop, ...]], ...] = ()

    def as_json(self) -> dict:
        return {"feature": self.feature, "symbol": self.symbol, "change": self.change, "detail": self.detail,
                "dependents": [{"feature": f, "path": [h.as_json() for h in path]} for f, path in self.dependents]}


@dataclass(frozen=True)
class Failing:
    """A scenario label or a cited test that failed, under the feature that cites it."""
    feature: str  # qualified record
    kind: str  # scenario or test
    item: str  # the tag, or the test's node id
    file: str  # the .feature file, or the test's file
    dependents: tuple[tuple[str, tuple[Hop, ...]], ...] = ()

    def as_json(self) -> dict:
        return {"feature": self.feature, "kind": self.kind, "item": self.item, "file": self.file,
                "dependents": [{"feature": f, "path": [h.as_json() for h in path]} for f, path in self.dependents]}


def contracts(registry: SymbolRegistry, index: Index) -> dict[str, Contract]:
    """Each registered symbol's id (without `symbol:`) -> its feature and its sidecar entry."""
    found: dict[str, Contract] = {}
    for symbol in registry.records:
        try:
            meta, _ = read_frontmatter(symbol.record, index)
        except LoadError:
            continue  # an unreadable sidecar is already reported by `ubiq check`
        entries = meta.get("symbols")
        entry = entries.get(symbol.name) if isinstance(entries, Mapping) else None
        if isinstance(entry, Mapping):
            found[symbol.id.removeprefix("symbol:")] = (symbol.feature, entry)
    return found


def _params(entry: Mapping[str, Any]) -> tuple[Mapping[str, Mapping[str, Any]], set[str]]:
    params = entry.get("params")
    params = params if isinstance(params, Mapping) else {}
    properties = params.get("properties")
    required = params.get("required")
    return ({k: v for k, v in properties.items() if isinstance(v, Mapping)} if isinstance(properties, Mapping) else {},
            {r for r in required if isinstance(r, str)} if isinstance(required, list) else set())


def _errors(entry: Mapping[str, Any]) -> set[str]:
    errors = entry.get("errors")
    names = errors.get("enum") if isinstance(errors, Mapping) else None
    return {n for n in names if isinstance(n, str)} if isinstance(names, list) else set()


def _result(entry: Mapping[str, Any]) -> Mapping[str, Any]:
    result = entry.get("result")
    return result if isinstance(result, Mapping) else {}


def _shape(spec: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in spec.items() if k not in _IGNORED}


def changes(old: Mapping[str, Any], new: Mapping[str, Any]) -> list[tuple[str, str]]:
    """The `(change, detail)` pairs by which `new` breaks a caller of `old`, sorted.

    A removed parameter, an added required parameter, a parameter that became required, and
    a parameter whose type or kind changed break a caller who passes it, or omits it. A changed
    result and an added error break a caller who relies on them. A changed type or result is
    always reported, because the sidecar names a type but cannot say whether it narrowed."""
    (before, needed_before), (after, needed_after) = _params(old), _params(new)
    found = [("removed-parameter", name) for name in before.keys() - after.keys()]
    found += [("added-required-parameter", name) for name in (after.keys() - before.keys()) & needed_after]
    found += [("parameter-now-required", name) for name in (before.keys() & after.keys() & needed_after) - needed_before]
    found += [("changed-parameter", name) for name in before.keys() & after.keys()
              if _shape(before[name]) != _shape(after[name])]
    if _shape(_result(old)) != _shape(_result(new)):
        found.append(("changed-result", ""))
    found += [("added-error", name) for name in _errors(new) - _errors(old)]
    return sorted(found)


def breaking(baseline: Mapping[str, Contract], head: Mapping[str, Contract],
             facts: Mapping[str, FeatureFacts], dependents: Dependents) -> list[Breaking]:
    """The breaking changes between two registries, under the owning feature, sorted by feature and symbol.

    A symbol that the head no longer registers is `removed-symbol`, under its baseline feature, which is
    still named when the head has no record for it (a feature removed together with its symbol)."""
    found: list[Breaking] = []
    for symbol in sorted(baseline):
        feature, old = baseline[symbol]
        if symbol in head:
            feature, new = head[symbol]
            pairs = changes(old, new)
        else:
            pairs = [("removed-symbol", "")]
        owner = facts.get(normalize(feature))
        # A feature removed together with its symbol has no head record: name it as the baseline wrote it.
        qualified = owner.term.qualified if owner else f"{FEATURE_NS}:{feature}"
        reach = tuple((f, tuple(path)) for f, path in dependents(feature)) if owner else ()
        found += [Breaking(qualified, symbol, change, detail, reach) for change, detail in pairs]
    return sorted(found, key=lambda b: (b.feature, b.symbol, b.change, b.detail))


def failing(results: Mapping[tuple[str, str], str], facts: Mapping[str, FeatureFacts],
            symbols: SymbolRegistry, dependents: Dependents, root: Path,
            rel: Callable[[Path], str]) -> list[Failing]:
    """The scenario tags and cited tests that failed, each under its feature, sorted.

    A feature's scenarios are the cases tagged with its name in the `.feature` file beside its record;
    its cited tests are its own `checks` and its symbols' `scenarios`."""
    owned: dict[str, set[str]] = {}
    for symbol in symbols.records:
        owned.setdefault(normalize(symbol.feature), set()).update(symbol.scenarios)
    found: list[Failing] = []
    for key, feature in facts.items():
        reach = tuple((f, tuple(path)) for f, path in dependents(feature.name or key))
        record = feature.term.qualified
        path = gherkin.feature_of(feature.term.file)
        if feature.scenario and results.get((rel(path), feature.name)) == "failed":
            found.append(Failing(record, "scenario", feature.name, rel(path), reach))
        for node in sorted(set(feature.checks) | owned.get(key, set())):
            if proof.outcome(results, [node]) == "failed":
                found.append(Failing(record, "test", node, node.split("::", 1)[0], reach))
    return sorted(found, key=lambda f: (f.feature, f.kind, f.item))


def markdown(broken: Iterable[Breaking], failed: Iterable[Failing]) -> list[str]:
    """Step-summary lines: each breaking change and failure with the features that depend on it."""
    def under(reach: tuple[tuple[str, tuple[Hop, ...]], ...]) -> str:
        return "; depended on by " + ", ".join(f"`{f}`" for f, _ in reach) if reach else ""

    lines: list[str] = []
    broken, failed = list(broken), list(failed)
    if broken:
        lines += ["Breaking contract changes:", ""]
        lines += [f"- `{b.feature}`: {b.change}{' `' + b.detail + '`' if b.detail else ''} of `{b.symbol}`{under(b.dependents)}"
                  for b in broken]
        lines.append("")
    if failed:
        lines += ["Failing scenarios and tests:", ""]
        lines += [f"- `{f.feature}`: {f.kind} `{f.item}` (`{f.file}`){under(f.dependents)}" for f in failed]
        lines.append("")
    return lines
