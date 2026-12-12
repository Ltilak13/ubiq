"""Check the record relationships asserted by opt-in, author-written Mermaid diagrams."""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from .check import Diagnostic
from .graph import Edge
from .markdown import read
from .records import Term
from .schemas import LoadError

if TYPE_CHECKING:
    from .index import Index

_MARKER = re.compile(r"%%\s+ubiq:check(?:\s+(.*))?")
_ID = r"[A-Za-z_](?:[A-Za-z0-9_]|-(?!->))*"
_LABEL = r'\["([^"]+)"\]'
_FLOW_NODE = re.compile(rf"({_ID})(?:{_LABEL})?")
_FLOW_ARROW = re.compile(r"\s*-->\s*(?:\|([^|]+)\|\s*)?")
_CLASS_NODE = re.compile(rf"class\s+({_ID})(?:{_LABEL})?")
_STATE_NODE = re.compile(rf'state\s+"([^"]+)"\s+as\s+({_ID})')
_ARROW = re.compile(rf"({_ID}|\[\*\])\s*-->\s*({_ID}|\[\*\])(?:\s*:\s*(\S+))?")


@dataclass
class Diagram:
    # Node declarations may follow their first use in an arrow.
    nodes: dict[str, int] = field(default_factory=dict)
    labels: dict[str, str] = field(default_factory=dict)
    arrows: list[tuple[str, str, str, int]] = field(default_factory=list)

    def node(self, name: str, label: str | None, line: int) -> None:
        if name != "[*]":
            self.nodes.setdefault(name, line)
        if label is not None:
            if name in self.labels and self.labels[name] != label:
                raise ValueError(f"conflicting labels for node {name!r}")
            self.labels[name] = label
            self.nodes[name] = line

    def statement(self, diagram_type: str, text: str, line: int) -> None:
        if diagram_type == "flowchart":
            left = _FLOW_NODE.match(text)
            if left:
                if left.end() == len(text):
                    self.node(left[1], left[2], line)
                    return
                arrow = _FLOW_ARROW.match(text, left.end())
                right = _FLOW_NODE.fullmatch(text, arrow.end()) if arrow else None
                if arrow and right:
                    self.node(left[1], left[2], line)
                    self.node(right[1], right[2], line)
                    self.arrows.append((left[1], right[1], arrow[1] or "", line))
                    return
        else:
            declaration = (_CLASS_NODE if diagram_type == "classDiagram" else _STATE_NODE).fullmatch(text)
            if declaration:
                name, label = declaration.groups()
                if diagram_type != "classDiagram":
                    name, label = label, name
                self.node(name, label, line)
                return
            arrow = _ARROW.fullmatch(text)
            if arrow:
                source, target, kind = arrow.groups()
                sentinel = "[*]" in (source, target)
                if not sentinel or diagram_type.startswith("stateDiagram"):
                    self.node(source, None, line)
                    self.node(target, None, line)
                    if not sentinel:
                        self.arrows.append((source, target, kind or "", line))
                    return
        raise ValueError(f"unsupported {diagram_type} statement {text!r}")


def _check_block(lines: list[str], start: int, path: Path, resolve: Callable[[str], Term],
                 relations: dict[tuple[str, str], set[str]]) -> list[Diagnostic]:
    marker = 0
    complete = False
    header = ""
    diagram = Diagram()
    diagnostics: list[Diagnostic] = []

    def warn(message: str, line: int) -> None:
        diagnostics.append(Diagnostic("W015", f"authored diagram: {message}", path, line))

    for number, raw in enumerate(lines, start):
        text = raw.strip()
        if directive := _MARKER.fullmatch(text):
            if marker or directive[1] not in (None, "complete"):
                warn("use one '%% ubiq:check' marker, optionally followed by 'complete'", number)
            marker = number
            complete = directive[1] == "complete"
        elif not text or text.startswith("%%"):
            continue
        elif not header:
            header = text.split()[0]
            if not re.fullmatch(r"flowchart\s+(?:TD|TB|BT|LR|RL)|classDiagram|stateDiagram(?:-v2)?", text):
                warn(f"unsupported diagram header {text!r}", number)
        elif not text.startswith(("accTitle:", "accDescr:")):
            try:
                diagram.statement(header, text, number)
            except ValueError as exc:
                warn(str(exc), number)

    if not marker:
        return []
    if not header:
        warn("missing diagram header", marker)
    records = {}
    for name, line in diagram.nodes.items():
        try:
            records[name] = resolve(diagram.labels.get(name, name)).qualified
        except LookupError as exc:
            warn(str(exc), line)
    shown = set()
    for source, target, kind, line in diagram.arrows:
        if source not in records or target not in records:
            continue
        pair = (records[source], records[target])
        kinds = relations.get(pair, set())
        matches = kinds & {kind} if kind else kinds
        if len(matches) == 1:
            shown.add((*pair, next(iter(matches))))
        elif not matches:
            warn(f"no {kind or 'matching'} edge from {pair[0]} to {pair[1]}", line)
        else:
            warn(f"label the arrow from {pair[0]} to {pair[1]} with one of {', '.join(sorted(kinds))}", line)
    if complete:
        nodes = set(records.values())
        expected = {(a, b, k) for (a, b), kinds in relations.items() if a in nodes and b in nodes for k in kinds}
        for a, b, k in sorted(expected - shown):
            warn(f"missing {k} arrow from {a} to {b}", marker)
    return diagnostics


def check(paths: list[Path], resolve: Callable[[str], Term], edges: list[Edge],
          index: Index | None = None) -> list[Diagnostic]:
    """E019 for each checked Mermaid diagram in `paths` that disagrees with the records;
    the documents are read through `index`."""
    relations: dict[tuple[str, str], set[str]] = defaultdict(set)
    for edge in edges:
        relations[edge.source.qualified, edge.target.qualified].add(edge.kind)
    diagnostics = []
    for path in paths:
        if path.suffix.lower() not in (".md", ".markdown"):
            continue
        try:
            doc = read(path, index)
        except LoadError:
            continue
        if "ubiq:check" in doc.text:
            for _, start, end in doc.blocks({"mermaid"}):
                body = doc.text[start:end]
                if "ubiq:check" in body:
                    diagnostics.extend(_check_block(body.splitlines(), doc.line(start), path, resolve, relations))
    return diagnostics
