"""A plan step's `advances` entries: the goal criteria it moves forward.

`advances: [{goal, criterion}]` names criteria of goal records. The schema annotates `goal`
with `x-ubiq-ref`, so a missing goal is E006 at the field's line (schemas.py). A goal that
exists but lacks the criterion is E006 at the entry's line (`advances_diagnostics`).

`needs_attention` is the sync's signal: a proved step whose criterion is not held. It reads
records only and is never drift.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import yaml

from . import xref
from .check import Diagnostic
from .globs import GlobError
from .records import DEFAULT_NS, FRONTMATTER_RE, normalize
from .schemas import _annotations, load_data

EDGE = "advances"


def advances_diagnostics(cfg) -> list[Diagnostic]:
    """E006 for each `advances` entry whose goal exists but has no such criterion."""
    found: list[Diagnostic] = []
    for spec in cfg.schemas:
        if spec.format != "frontmatter":
            continue
        try:
            annotations = [a for a in _annotations(cfg.root, spec.schema)
                           if a.ref.edge == EDGE and a.steps and a.steps[-1] == ("key", "goal")]
        except (OSError, UnicodeError, ValueError, TypeError, KeyError, yaml.YAMLError, RecursionError):
            continue  # an unreadable schema is E008
        if not annotations:
            continue
        for annotation in annotations:
            criteria = _criteria(cfg, annotation.ref.ns)
            for path in _files(cfg, spec):
                try:
                    data = load_data(path, frontmatter=True)
                    match = FRONTMATTER_RE.match(path.read_text(encoding="utf-8"))
                except (OSError, UnicodeError, ValueError, TypeError, yaml.YAMLError, RecursionError):
                    continue  # E005 and E009 report it
                text = match.group(1) if match else ""
                for keys, entries in _entries(data, annotation.steps[:-1]):
                    for index, entry in enumerate(entries):
                        goal, criterion = entry.get("goal"), entry.get("criterion")
                        if (isinstance(goal, str) and isinstance(criterion, str) and goal in criteria
                                and criterion not in criteria[goal]):
                            found.append(Diagnostic(
                                "E006", f"{EDGE}: '{criterion}' names no criterion of {goal} "
                                        f"(expected a criterion)", path, _entry_line(text, keys, index)))
    return found


def needs_attention(plans: Sequence[Mapping[str, Any]], goals: Sequence[Mapping[str, Any]],
                    proof_of: Callable[[Mapping[str, Any], str], str],
                    held: Callable[[Mapping[str, Any], str], bool]) -> list[dict[str, Any]]:
    """One `needs-attention` action for each proved step whose advanced criterion is not held.

    `proof_of(plan, step)` is the step's proof text, or '' while it is unproved; `held(goal, ac)`
    says whether the criterion holds or is deferred. An entry that names no known goal or
    criterion is skipped: `ubiq check` reports it (E006).
    """
    by_name = {goal["name"]: goal for goal in goals}
    found: list[dict[str, Any]] = []
    for plan in plans:
        if plan.get("status") == "abandoned":
            continue
        for step, spec in plan["steps"].items():
            entries = spec.get(EDGE)
            if not isinstance(entries, list) or not entries:
                continue
            proof = proof_of(plan, step)
            if not proof:
                continue
            for entry in entries:
                goal = by_name.get(entry.get("goal"))
                if goal is None or entry.get("criterion") not in goal["criteria"]:
                    continue
                if not held(goal, entry["criterion"]):
                    found.append({"action": "needs-attention", "plan": plan["name"], "step": step,
                                  "goal": goal["name"], "criterion": entry["criterion"], "proof": proof,
                                  "reason": "a proved step advances a criterion that is neither met nor deferred"})
    return found


def describe(action: Mapping[str, Any]) -> str:
    """The stderr line for one `needs-attention` action."""
    return (f"needs attention: step {action['plan']}/{action['step']} is proved and advances "
            f"{action['goal']} {action['criterion']}, which is not met or deferred; reassess the criterion "
            f"({action['proof']})")


def _files(cfg, spec) -> list[Path]:
    paths: set[Path] = set()
    for pattern in spec.files:
        try:
            paths.update(p for p in pattern.walk(cfg.ignore) if not any(g.matches(p) for g in cfg.ignore))
        except GlobError:
            continue
    return sorted(paths)


def _criteria(cfg, namespace: str) -> dict[str, set[str]]:
    """The criterion labels of each record in `namespace` that has a `criteria` mapping, by name."""
    wanted = normalize(namespace)
    found: dict[str, set[str]] = {}
    for rule in cfg.glossary:
        if normalize(rule.ns or DEFAULT_NS) != wanted:
            continue
        try:
            paths = sorted(rule.glob.walk(cfg.ignore))
        except GlobError:
            continue
        for path in paths:
            try:
                data = load_data(path, frontmatter=True)
            except (OSError, UnicodeError, ValueError, TypeError, yaml.YAMLError, RecursionError):
                continue
            if isinstance(data, Mapping) and isinstance(data.get("name"), str) \
                    and isinstance(data.get("criteria"), Mapping):
                found[data["name"]] = {str(label) for label in data["criteria"]}
    return found


def _entries(data: Any, steps: tuple[xref.Step, ...], keys: tuple[str, ...] = ()):
    """(object keys, list of entry mappings) for each list at `steps`, where `steps` ends in `items`."""
    if not steps or steps[-1][0] != "items":
        return
    if len(steps) == 1:
        if isinstance(data, list):
            yield keys, [item if isinstance(item, Mapping) else {} for item in data]
        return
    kind, name = steps[0]
    if not isinstance(data, Mapping):
        return
    for key, item in data.items():
        if (kind == "key" and key == name) or (kind == "pattern" and re.search(name, key)):
            yield from _entries(item, steps[1:], (*keys, key))


def _entry_line(text: str, keys: tuple[str, ...], index: int) -> int:
    """The file line of the `index`th item of the list at `keys`; the list's own line when it cannot tell."""
    start = xref.line_of(text, keys) - 2
    lines = text.splitlines()
    indent = None
    seen = -1
    for number in range(start + 1, len(lines)):
        line = lines[number]
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        width = len(line) - len(line.lstrip())
        item = line.lstrip().startswith("-")
        if indent is None:
            if not item:
                break
            indent = width
        if width < indent or (width == indent and not item):
            break
        if width == indent and item:
            seen += 1
            if seen == index:
                return number + 2
    return start + 2
