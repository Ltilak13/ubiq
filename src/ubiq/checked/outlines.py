"""Check the sections that a document says other documents have, in order (W027).

A document marks the rule that it states about headings:

    <!-- ubiq:check as=outline files="docs/goals/*-goal.md" sections="Objective,Acceptance evidence" -->
    Each goal explains its objective, then states its acceptance evidence.
    <!-- /ubiq:check -->

Each document that `files` selects, or the marked document itself without `files`, must have an ATX
heading for each section, in the order that `sections` lists them. `level` (default 2) selects the
headings. Other headings may stand between and after. Heading text is compared as rendered, without
a leading number such as `1.`, and ignoring case. A missing section is reported at line 1 of the
document that lacks it, and a section that comes after one it should precede is reported at its
heading. The text between the markers is free prose, and nothing here writes a document.
"""

from __future__ import annotations

import re
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING

from ..base import Diagnostic
from ..blocks import Block
from ..globs import Glob
from .authored import Structure

if TYPE_CHECKING:
    from ..index import Index

_NUMBER = re.compile(r"^\d+(?:\.\d+)*\.?\s+")


def _sections(attrs: dict[str, str]) -> list[str]:
    return [name for name in (part.strip() for part in attrs.get("sections", "").split(",")) if name]


def _validate(attrs: dict[str, str]) -> str:
    if not _sections(attrs):
        return "missing attribute sections= (headings separated by commas)"
    if "level" in attrs and attrs["level"] not in ("1", "2", "3", "4", "5", "6"):
        return f"level takes a heading level from 1 to 6, not {attrs['level']!r}"
    return ""


OUTLINE = Structure("outline", "W027", "checked outline", _validate)


def _name(text: str) -> str:
    return _NUMBER.sub("", " ".join(text.replace("`", "").split())).casefold()


def _check(path: Path, block: Block, target: Path, index: Index) -> list[tuple[str, int]]:
    """The message and line of each section of `target` that the marker in `path` does not find in order."""
    document = index.entry(target).document
    if isinstance(document, Exception):
        return []
    level = int(block.attrs.get("level", "2"))
    headings = [(line, _name(text)) for line, lvl, text in document.outline if lvl == level]
    root = index.config.root
    rule = f"{path.relative_to(root).as_posix()}:{block.line}"
    wanted = _sections(block.attrs)
    found: list[tuple[str, int]] = []
    lines: list[int | None] = []
    for section in wanted:
        line = next((number for number, name in headings if name == _name(section)), None)
        lines.append(line)
        if line is None:
            found.append((f"missing section {section!r} (a {'level ' + str(level)} heading, required by {rule})", 1))
    placed = [(section, line) for section, line in zip(wanted, lines) if line is not None]
    for (section, line), (after, later) in pairwise(placed):
        if later < line:
            found.append((f"section {section!r} comes after {after!r} (required order: {', '.join(wanted)}, by {rule})", line))
    return found


def check(docs: list[Path], index: Index) -> list[Diagnostic]:
    """W027 for each marker in `docs` that cannot be read or selects no document, and for each
    section that a selected document lacks or misorders; the documents are read through `index`."""
    root = index.config.root
    diagnostics = []
    for path, block in OUTLINE.find(docs, index):
        if block.problem:
            diagnostics.append(Diagnostic(OUTLINE.code, f"{OUTLINE.label}: {block.problem}", path, block.line))
            continue
        if "files" in block.attrs:
            glob = Glob.parse(block.attrs["files"], root)
            targets = [doc for doc in docs if doc.suffix.lower() in (".md", ".markdown") and glob.matches(doc)]
            if not targets:
                diagnostics.append(Diagnostic(OUTLINE.code, f"{OUTLINE.label}: files={block.attrs['files']} matches no document",
                                              path, block.line))
        else:
            targets = [path]
        for target in targets:
            diagnostics += [Diagnostic(OUTLINE.code, f"{OUTLINE.label}: {message}", target, line)
                            for message, line in _check(path, block, target, index)]
    return diagnostics
