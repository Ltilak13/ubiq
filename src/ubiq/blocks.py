"""Generated blocks that a document keeps between `<!-- ubiq:<name> -->` markers.

    <!-- ubiq:related target=v0.14.0 edge=introduced_in -->
    | Record | Declared in |
    | --- | --- |
    <!-- /ubiq:related -->

Each marker stands on its own line. The opening marker takes `key=value` attributes,
quoted as in a shell. Markers inside fenced code blocks are examples, not blocks.

A `Marker` describes one kind of block: its name, its attributes, and the warning that
`ubiq check` reports when a block cannot be read or differs from the records.

A `Pair` is the other style, with no attributes and the names `:start` and `:end`:

    <!-- ubiq:readme:start -->
    - [Runs the audit.](skills/closeout/SKILL.md#summary)
    <!-- ubiq:readme:end -->

`parse` returns a `Block` for each marker in both styles, and `replace` rewrites the lines
between one block's markers.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .check import Diagnostic
    from .index import Index

FENCE = re.compile(r"^\s{0,3}(?P<mark>`{3,}|~{3,})\s*(?P<info>[^`]*)$")


def closes(line: str, opening: str) -> bool:
    """Whether `line` closes the fence that the run `opening` (such as "```") opened."""
    m = FENCE.match(line)
    return bool(m and not m["info"].strip() and m["mark"][0] == opening[0]
                and len(m["mark"]) >= len(opening))


@dataclass
class Block:
    line: int                       # the opening marker's line, counted from 1
    attrs: dict[str, str]
    problem: str = ""               # why the block cannot be read
    body: list[str] = field(default_factory=list)  # the lines between the markers
    end: int = 0                    # the closing marker's line, or 0 when there is none


@dataclass(frozen=True)
class Marker:
    name: str                       # `graph` for `<!-- ubiq:graph -->`
    code: str                       # the warning `check` reports
    label: str                      # names the block in that warning
    keys: tuple[str, ...]           # the attributes the opening marker takes
    flags: tuple[str, ...] = ()     # attributes whose only value is `true`
    required: tuple[str, ...] = ()
    validate: Callable[[dict[str, str]], str] | None = None  # another problem, checked before flags

    @cached_property
    def _open(self) -> re.Pattern[str]:
        return re.compile(rf"^\s*<!--\s*ubiq:{re.escape(self.name)}(?P<attrs>(?:\s[^>]*?)?)\s*-->\s*$")

    @cached_property
    def _close(self) -> re.Pattern[str]:
        return re.compile(rf"^\s*<!--\s*/ubiq:{re.escape(self.name)}\s*-->\s*$")

    def parse(self, text: str) -> list[Block]:
        """Every block outside fenced code, in document order."""
        return _scan(text, self._open, self._close, lambda m: self._attrs(m["attrs"]),
                     f"<!-- /ubiq:{self.name} -->", skip_fences=False)

    def _attrs(self, raw: str) -> tuple[dict[str, str], str]:
        attrs: dict[str, str] = {}
        try:
            words = shlex.split(raw)
        except ValueError as exc:
            return attrs, f"unreadable attributes ({exc})"
        for word in words:
            key, sep, value = word.partition("=")
            if not sep or key not in self.keys or not value:
                return attrs, f"unknown attribute {word!r} (use {', '.join(f'{k}=' for k in self.keys)})"
            if key in attrs:
                return attrs, f"attribute {key!r} given twice"
            attrs[key] = value
        # `validate` comes first so that graph markers keep the problem they reported before.
        if self.validate and (problem := self.validate(attrs)):
            return attrs, problem
        if (flag := next((k for k in self.flags if attrs.get(k, "true") != "true"), None)):
            return attrs, f"{flag} takes only the value true"
        if (missing := next((k for k in self.required if k not in attrs), None)):
            return attrs, f"missing attribute {missing}="
        return attrs, ""

    def find(self, docs: Iterable[Path], index: Index | None = None) -> Iterator[tuple[Path, Block]]:
        """Each block in the Markdown files among `docs`, read through `index`. An unreadable
        file has none."""
        from .index import entry  # the index imports this module through scan
        for path in docs:
            if path.suffix.lower() not in (".md", ".markdown"):
                continue
            text = entry(path, index).text
            if isinstance(text, Exception):
                continue
            if f"ubiq:{self.name}" in text:
                for block in self.parse(text):
                    yield path, block

    def check(self, docs: Iterable[Path],
              stale: Callable[[Block], tuple[str, int] | None],
              index: Index | None = None) -> list[Diagnostic]:
        """`code` for each block in `docs` that cannot be read or that `stale` reports.
        The documents are read through `index`.

        `stale` compares a readable block with the records and returns the message and line
        to report, or None when the block is current. It raises LookupError when the
        attributes select nothing.
        """
        # Imported here: `check` imports `scan`, and `scan` imports this module.
        from .check import Diagnostic

        diags: list[Diagnostic] = []
        for path, block in self.find(docs, index):
            if block.problem:
                diags.append(Diagnostic(self.code, f"{self.label}: {block.problem}", path, block.line))
                continue
            try:
                found = stale(block)
            except LookupError as exc:
                diags.append(Diagnostic(self.code, f"{self.label}: {exc}", path, block.line))
                continue
            if found:
                diags.append(Diagnostic(self.code, found[0], path, found[1]))
        return diags


def _scan(text: str, opening: re.Pattern[str], closing: re.Pattern[str],
          read_open: Callable[[re.Match[str]], tuple[dict[str, str], str]],
          closing_text: str, *, skip_fences: bool) -> list[Block]:
    """The blocks that `opening` and `closing` mark outside fenced code, in document order.

    With `skip_fences`, markers in fenced code inside a block are examples too. Without it,
    the first closing marker ends the block, as graph and related blocks always did.
    """
    lines = text.splitlines()
    found: list[Block] = []
    fence = ""
    i = 0
    while i < len(lines):
        line = lines[i]
        if fence:
            if closes(line, fence):
                fence = ""
        elif (m := FENCE.match(line)):
            fence = m["mark"]
        elif (match := opening.match(line)):
            attrs, problem = read_open(match)
            block = Block(i + 1, attrs, problem)
            found.append(block)
            end = _closing(lines, i, opening, closing, skip_fences)
            if end is None:
                block.problem = block.problem or f"no closing {closing_text} marker"
            else:
                block.body, block.end = lines[i + 1:end], end + 1
                i = end
        i += 1
    return found


def _closing(lines: list[str], start: int, opening: re.Pattern[str], closing: re.Pattern[str],
             skip_fences: bool) -> int | None:
    """The index of the line that closes the block opened on line `start`, or None.

    None when another opening marker or the end of the text comes first.
    """
    fence = ""
    for j in range(start + 1, len(lines)):
        line = lines[j]
        if fence:
            if closes(line, fence):
                fence = ""
        elif skip_fences and (m := FENCE.match(line)):
            fence = m["mark"]
        elif closing.match(line):
            return j
        elif opening.match(line):
            return None
    return None


@dataclass(frozen=True)
class Pair:
    """A `<!-- ubiq:<name>:start -->` ... `<!-- ubiq:<name>:end -->` pair with no attributes.

    `name` is the text before `:start`, such as `ubiq:readme` or `ubiq-decisions`. Each
    marker stands on its own line, and markers inside fenced code are examples.
    """

    name: str

    @cached_property
    def _open(self) -> re.Pattern[str]:
        return re.compile(rf"^\s*<!--\s*{re.escape(self.name)}:start\s*-->\s*$")

    @cached_property
    def _close(self) -> re.Pattern[str]:
        return re.compile(rf"^\s*<!--\s*{re.escape(self.name)}:end\s*-->\s*$")

    @property
    def start(self) -> str:
        """The opening marker as generators write it."""
        return f"<!-- {self.name}:start -->"

    @property
    def end(self) -> str:
        """The closing marker as generators write it."""
        return f"<!-- {self.name}:end -->"

    def parse(self, text: str) -> list[Block]:
        """Every pair outside fenced code, in document order."""
        return _scan(text, self._open, self._close, lambda _m: ({}, ""), self.end, skip_fences=True)


def replace(text: str, block: Block, lines: list[str]) -> str:
    """`text` with `lines` between the markers of `block`, a block that `parse` found in it."""
    if not block.end:
        raise ValueError(f"the block at line {block.line} has no closing marker")
    old = text.splitlines(keepends=True)
    opening = old[block.line - 1]
    newline = opening[len(opening.rstrip("\r\n")):] or "\n"
    return "".join([*old[:block.line], *(line + newline for line in lines), *old[block.end - 1:]])
