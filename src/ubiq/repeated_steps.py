"""Setup steps that every scenario of a feature or rule repeats (W032).

When every scenario of a scope starts with the same context steps, they belong in its
`Background`. Decision [0041](../../docs/decisions/0041-repeated-steps.md) gives the rules: which
steps count, what a scope is, and where a repetition is reported.

The fences of one Markdown file form one feature, and every line outside them is blanked, so a
step keeps its line in the file. A file that does not parse, or an install without the gherkin
extra, reports nothing.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from itertools import takewhile
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .base import Diagnostic, GherkinMissing
from .markdown import DOC_SUFFIXES, Document, blank
from .scenarios import _gherkin

if TYPE_CHECKING:
    from .index import Index

CODE = "W032"
_PLACEHOLDER = re.compile(r"<[^<>]+>")


def gherkin_text(path: Path, index: Index) -> str | None:
    """The Gherkin that `path` holds, with each step on its own line in the file; None for none.

    A `.feature` file is Gherkin whole. A Markdown file's `gherkin` fences are joined in order into
    one feature, and every line outside them is blanked."""
    entry = index.entry(path)
    if path.suffix == ".feature":
        text = entry.text
        return text if isinstance(text, str) else None
    if path.suffix.lower() not in DOC_SUFFIXES:
        return None
    document = entry.document
    if not isinstance(document, Document) or "gherkin" not in document.text:
        return None
    parts: list[str] = []
    end = 0
    for _, start, stop in document.blocks({"gherkin"}):
        parts += [blank(document.text[end:start]), document.text[start:stop]]
        end = stop
    return "".join(parts) or None


def _context_run(scenario: Mapping[str, Any]) -> list[tuple[Any, ...]]:
    """The context steps a scenario starts with, each as (identity, line)."""
    outline = bool(scenario.get("examples"))
    run: list[tuple[Any, ...]] = []
    for step in scenario.get("steps", []):
        kind = step.get("keywordType")
        if kind != "Context" and not (kind == "Conjunction" and run):
            break
        doc = step.get("docString") or {}
        table = tuple(tuple(cell["value"] for cell in row["cells"])
                      for row in (step.get("dataTable") or {}).get("rows", []))
        words = [step["text"], doc.get("content", ""), *(cell for row in table for cell in row)]
        if outline and any(_PLACEHOLDER.search(word) for word in words):
            break
        identity = (step["text"], doc.get("content"), doc.get("mediaType"), table)
        run.append((identity, step["location"]["line"]))
    return run


def _shared(scenarios: Sequence[Mapping[str, Any]]) -> tuple[int, int] | None:
    """(steps, line of the first) that every scenario of a scope starts with; None if none."""
    if len(scenarios) < 2:
        return None
    runs = [_context_run(s) for s in scenarios]
    count = sum(1 for _ in takewhile(lambda steps: len({identity for identity, _ in steps}) == 1, zip(*runs)))
    return (count, runs[0][0][1]) if count else None


def _scopes(feature: Mapping[str, Any]) -> Iterator[tuple[str, int, int, int]]:
    """(scope name, scenarios, shared steps, line) for each scope that repeats steps."""
    def scenarios(children: Iterable[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
        return [child["scenario"] for child in children if "scenario" in child]
    children = feature.get("children", [])
    rules = [child["rule"] for child in children if "rule" in child]
    if not any("background" in child for rule in rules for child in rule.get("children", [])):
        everything = scenarios(children) + [s for rule in rules for s in scenarios(rule.get("children", []))]
        if shared := _shared(everything):
            yield f'"{feature.get("name", "")}"', len(everything), *shared
            return
    for rule in rules:
        own = scenarios(rule.get("children", []))
        if shared := _shared(own):
            yield f'rule "{rule.get("name", "")}"', len(own), *shared


def check(docs: Iterable[Path], index: Index) -> list[Diagnostic]:
    """W032 for each feature or rule in `docs`, read through `index`, whose scenarios all start
    with the same context steps."""
    found: list[Diagnostic] = []
    for path in docs:
        text = gherkin_text(path, index)
        if text is None:
            continue
        try:
            gherkin = _gherkin()
        except GherkinMissing:
            return []
        try:
            feature = gherkin.parser.Parser().parse(text).get("feature") or {}
        except gherkin.errors.CompositeParserException:
            continue
        for scope, count, steps, line in _scopes(feature):
            noun = "step" if steps == 1 else "steps"
            pronoun = "it" if steps == 1 else "them"
            found.append(Diagnostic(CODE, f"all {count} scenarios of {scope} start with the same {steps} {noun}; "
                                          f"move {pronoun} to a Background", path, line))
    return found
