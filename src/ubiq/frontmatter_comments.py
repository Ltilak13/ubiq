"""Frontmatter values that a ` #` comment cuts short (W033).

YAML ends a plain scalar at whitespace followed by `#`, so `gap: merged (PR #60) and more` parses
as `merged (PR` and the rest is a comment. A comment that the author meant has a space after the
`#`; text right after it is cut-off prose. A quoted scalar and a block scalar are never cut.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from .base import FRONTMATTER_RE, Diagnostic
from .markdown import DOC_SUFFIXES

if TYPE_CHECKING:
    from .index import Index

CODE = "W033"
_CUT = re.compile(r"\s+#\S")


def _cuts(node: yaml.Node, lines: list[str]) -> Iterator[tuple[int, str, str]]:
    """(line index, parsed value, dropped text) for each single-line plain scalar under `node`."""
    if isinstance(node, yaml.ScalarNode):
        if node.style is None and node.start_mark.line == node.end_mark.line:
            rest = lines[node.end_mark.line][node.end_mark.column:]
            if _CUT.match(rest):
                yield node.end_mark.line, node.value, rest.strip()
    elif isinstance(node, yaml.SequenceNode):
        for child in node.value:
            yield from _cuts(child, lines)
    elif isinstance(node, yaml.MappingNode):
        for key, value in node.value:
            yield from _cuts(key, lines)
            yield from _cuts(value, lines)


def check(docs: Iterable[Path], index: Index) -> list[Diagnostic]:
    """W033 for each plain scalar of the frontmatter of `docs`, read through `index`, that a ` #`
    comment cuts short. A file whose frontmatter does not parse reports nothing here."""
    found: list[Diagnostic] = []
    for path in docs:
        if path.suffix.lower() not in DOC_SUFFIXES:
            continue
        text = index.entry(path).text
        match = FRONTMATTER_RE.match(text) if isinstance(text, str) else None
        if match is None:
            continue
        offset = text.count("\n", 0, match.start(1))
        try:
            root = yaml.compose(match.group(1))
        except yaml.YAMLError:
            continue
        if root is None:
            continue
        for line, value, dropped in _cuts(root, match.group(1).split("\n")):
            found.append(Diagnostic(CODE, f'the value "{value}" ends at " {dropped}", which YAML reads as a '
                                          "comment; quote the value", path, offset + line + 1))
    return found
