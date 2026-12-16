"""Feature-level change impact (`ubiq impact --since REV --features`).

A changed line maps to the symbol whose definition or sidecar entry holds it, and the
symbol to its owning feature. A changed feature record involves that feature. These
features are directly involved. Every feature that requires an involved feature, or
interacts with one (interactions.py), is indirectly involved, with the shortest path
that reaches it. The report lists each involved feature's cited tests (its own
`checks:` and its symbols' `scenarios`) and the scenarios tagged with its name in the
`.feature` file beside its record. Two involved features that declare each other in
`conflicts_with` are flagged. See "Feature impact" in docs/spec.md.
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from . import scenarios as gherkin
from .graph import Edge
from .interactions import FeatureFacts
from .records import normalize
from .symbols import Symbol, SymbolRegistry


@dataclass(frozen=True)
class Cause:
    """Why a feature is directly involved."""
    kind: str  # symbol or record
    item: str  # the symbol id without `symbol:`, or the record file
    file: str
    side: str  # head or baseline

    def as_json(self) -> dict:
        return {"kind": self.kind, "item": self.item, "file": self.file, "side": self.side}


@dataclass(frozen=True)
class Hop:
    """One step outward: `source` is involved, so `target` is too."""
    kind: str  # requires or interacts
    source: str
    target: str
    reason: str = ""  # what an interaction shares

    def as_json(self) -> dict:
        out = {"kind": self.kind, "from": self.source, "to": self.target}
        return {**out, "reason": self.reason} if self.reason else out


@dataclass
class Involved:
    facts: FeatureFacts
    direct: bool
    causes: list[Cause] = field(default_factory=list)
    path: list[Hop] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    scenarios: list[dict] = field(default_factory=list)

    @property
    def record(self) -> str:
        return self.facts.term.qualified

    def as_json(self, rel: Callable[[Path], str]) -> dict:
        return {"feature": self.record, "name": self.facts.name,
                "involvement": "direct" if self.direct else "indirect",
                "file": rel(self.facts.term.file),
                "causes": [c.as_json() for c in self.causes],
                "path": [h.as_json() for h in self.path],
                "tests": self.tests, "scenarios": self.scenarios}


def _sidecar_spans(symbols: Iterable[Symbol]) -> dict[Path, list[tuple[int, int, Symbol]]]:
    """Each sidecar's symbol entries: from the entry's key to the line before the next key."""
    by_file: dict[Path, list[Symbol]] = {}
    for s in symbols:
        by_file.setdefault(s.record, []).append(s)
    spans: dict[Path, list[tuple[int, int, Symbol]]] = {}
    for file, entries in by_file.items():
        entries.sort(key=lambda s: s.line)
        ends = [s.line - 1 for s in entries[1:]] + [10 ** 9]
        spans[file] = [(s.line, end, s) for s, end in zip(entries, ends)]
    return spans


def touched(registry: SymbolRegistry, lines: Mapping[str, set[int]],
             rel: Callable[[Path], str]) -> list[tuple[Symbol, str]]:
    """The symbols whose definition or sidecar entry holds a changed line, with that file."""
    found: list[tuple[Symbol, str]] = []
    for s in registry.records:
        module = lines.get(rel(s.module), set())
        if any(s.lines[0] <= n <= s.lines[1] for n in module):
            found.append((s, rel(s.module)))
    for file, spans in _sidecar_spans(registry.records).items():
        changed = lines.get(rel(file), set())
        found += [(s, rel(file)) for first, last, s in spans if any(first <= n <= last for n in changed)]
    return found


def _neighbours(facts: Mapping[str, FeatureFacts], interactions: Iterable[Edge] = ()) -> dict[str, list[Hop]]:
    """Feature key -> the hops that leave it, sorted, so a walk is deterministic.

    A `requires` hop runs from the required feature to the one that requires it. An interaction has
    no direction, so it adds a hop each way."""
    by_record = {f.term.qualified: key for key, f in facts.items()}
    out: dict[str, list[Hop]] = {key: [] for key in facts}
    for key, f in facts.items():
        for need in f.requires:
            if (needed := normalize(need)) in facts:
                out[needed].append(Hop("requires", needed, key))
    for e in interactions:
        a, b = by_record.get(e.source.qualified), by_record.get(e.target.qualified)
        if a is not None and b is not None:
            out[a].append(Hop("interacts", a, b, e.reason))
            out[b].append(Hop("interacts", b, a, e.reason))
    for hops in out.values():
        hops.sort(key=lambda h: (h.target, h.kind, h.reason))
    return out


def _scenarios(f: FeatureFacts, rel: Callable[[Path], str]) -> list[dict]:
    path = gherkin.feature_of(f.term.file)
    if not f.scenario or not path.is_file():
        return []
    try:
        cases = gherkin.parse(path.read_text(encoding="utf-8"), plan_tags=True)
    except (OSError, UnicodeDecodeError):
        return []
    return [{"file": rel(path), "line": c.line, "name": c.name} for c in cases if f.name in c.labels]


def involved(facts: Mapping[str, FeatureFacts], interactions: Iterable[Edge],
             head: SymbolRegistry, baseline: SymbolRegistry,
             head_lines: Mapping[str, set[int]], baseline_lines: Mapping[str, set[int]],
             head_rel: Callable[[Path], str], baseline_rel: Callable[[Path], str],
             depth: int | None = None) -> list[Involved]:
    """The features a change involves: direct ones first, then indirect ones by distance."""
    found: dict[str, Involved] = {}

    def involve(name: str, cause: Cause) -> None:
        key = normalize(name)
        if key in facts:
            item = found.setdefault(key, Involved(facts[key], True))
            # The head comes first, so a symbol changed on both sides is named once.
            if not any((c.kind, c.item) == (cause.kind, cause.item) for c in item.causes):
                item.causes.append(cause)

    for side, registry, lines, rel in (("head", head, head_lines, head_rel),
                                       ("baseline", baseline, baseline_lines, baseline_rel)):
        for symbol, file in touched(registry, lines, rel):
            involve(symbol.feature, Cause("symbol", symbol.id.removeprefix("symbol:"), file, side))
    for key, f in facts.items():
        file = head_rel(f.term.file)
        if file in head_lines:
            involve(key, Cause("record", file, file, "head"))
    for item in found.values():
        item.causes.sort(key=lambda c: (c.kind, c.item, c.file, c.side))

    hops = _neighbours(facts, interactions)
    frontier = sorted(found)
    level = 0
    while frontier and (depth is None or level < depth):
        nxt = []
        for key in frontier:
            for hop in hops[key]:
                if hop.target not in found:
                    found[hop.target] = Involved(facts[hop.target], False,
                                                 path=[*found[key].path, hop])
                    nxt.append(hop.target)
        frontier = sorted(nxt)
        level += 1

    owned: dict[str, set[str]] = {}
    for s in head.records:
        owned.setdefault(normalize(s.feature), set()).update(s.scenarios)
    for key, item in found.items():
        item.tests = sorted(set(item.facts.checks) | owned.get(key, set()))
        item.scenarios = _scenarios(item.facts, head_rel)
        item.path = [Hop(h.kind, facts[h.source].term.qualified, facts[h.target].term.qualified, h.reason)
                     for h in item.path]
    return sorted(found.values(), key=lambda i: (not i.direct, len(i.path), i.record))


@dataclass(frozen=True)
class Conflict:
    """Two involved features that declare `conflicts_with` each other."""
    first: str
    second: str
    file: str
    line: int

    def as_json(self) -> dict:
        return {"features": [self.first, self.second], "file": self.file, "line": self.line}


def conflicts(items: Iterable[Involved], rel: Callable[[Path], str]) -> list[Conflict]:
    """Each pair of involved features that one declares in `conflicts_with`, once, sorted.

    `ubiq check` requires the declaration on both sides (E009); the first feature's
    field locates the conflict."""
    by_key = {normalize(i.facts.name): i for i in items}
    found: dict[tuple[str, str], Conflict] = {}
    for key in sorted(by_key, key=lambda k: by_key[k].record):
        item = by_key[key]
        for other in item.facts.conflicts:
            partner = by_key.get(normalize(other))
            if partner is None or partner is item:
                continue
            first, second = sorted((item, partner), key=lambda i: i.record)
            found.setdefault((first.record, second.record), Conflict(
                first.record, second.record, rel(first.facts.term.file),
                (first.facts.lines or {}).get("conflicts_with", 0)))
    return sorted(found.values(), key=lambda c: (c.first, c.second))


def describe(item: Involved) -> str:
    """How the change reaches a feature: its causes, or its path from a direct feature."""
    if item.direct:
        return ", ".join(f"{c.kind} {c.item}" + (" (baseline)" if c.side == "baseline" else "")
                         for c in item.causes)
    return " ".join([item.path[0].source] + [
        f"-interacts-> {h.target} (shares {h.reason})" if h.kind == "interacts"
        else f"<-requires- {h.target}" for h in item.path])


def markdown(items: list[Involved], since: str, clashes: Iterable[Conflict] = ()) -> list[str]:
    """A step-summary section: conflicts, one table row per involved feature, then what to run."""
    lines = [f"### Features involved since {since}", ""]
    if not items:
        return lines + ["No feature is involved."]
    clashes = list(clashes)
    if clashes:
        lines += ["This change involves features declared to conflict:", ""]
        lines += [f"- `{c.first}` and `{c.second}` (`{c.file}:{c.line}`)" for c in clashes]
        lines.append("")
    lines += ["| Feature | Involvement | How |", "| --- | --- | --- |"]
    for item in items:
        how = describe(item).replace("|", "\\|")
        lines.append(f"| `{item.facts.name}` | {'direct' if item.direct else 'indirect'} | {how} |")
    tests = sorted({t for item in items for t in item.tests})
    cases = sorted({(s["file"], s["line"], s["name"]) for item in items for s in item.scenarios})
    if tests or cases:
        lines += ["", "Run these tests and scenarios:", ""]
        lines += [f"- `{t}`" for t in tests]
        lines += [f"- {name} (`{file}:{line}`)" for file, line, name in cases]
    return lines


def dependents(facts: Mapping[str, FeatureFacts]) -> Callable[[str], list[tuple[str, list[Hop]]]]:
    """A lookup from a feature (any spelling of its name) to the features that depend on it.

    A dependent requires the feature, or requires another dependent. An interaction has no
    direction, so it makes no dependent. Each comes with the shortest path from the feature,
    nearest first, then by qualified name."""
    hops = _neighbours(facts)

    def reach(name: str) -> list[tuple[str, list[Hop]]]:
        start = normalize(name)
        if start not in facts:
            return []
        paths: dict[str, list[Hop]] = {start: []}
        frontier = [start]
        while frontier:
            nxt = []
            for key in frontier:
                for hop in hops[key]:
                    if hop.target not in paths:
                        paths[hop.target] = [*paths[key], hop]
                        nxt.append(hop.target)
            frontier = sorted(nxt)
        found = [(facts[key].term.qualified,
                  [Hop(h.kind, facts[h.source].term.qualified, facts[h.target].term.qualified, h.reason)
                   for h in path]) for key, path in paths.items() if key != start]
        return sorted(found, key=lambda item: (len(item[1]), item[0]))
    return reach
