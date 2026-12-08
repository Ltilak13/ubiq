"""Mermaid output for `ubiq graph --format mermaid` and `<!-- ubiq:graph -->` blocks (W009).

A document keeps a generated diagram between markers:

    <!-- ubiq:graph target=apply-ubiq kind=include -->
    ```mermaid
    flowchart LR
      accTitle: Dependencies of skill:apply ubiq
      accDescr: 2 records joined by 1 include edge.
      apply-ubiq --> schema-workflow
    ```
    <!-- /ubiq:graph -->

`ubiq check` compares the fenced block with what `ubiq graph` would print for the same
selection and reports W009 where they differ. `blocks.py` reads the markers.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Callable
from pathlib import Path
from urllib.parse import quote

from .blocks import FENCE, Block, Marker, closes, replace
from .check import Diagnostic
from .graph import Edge
from .records import Term

_UNSAFE = re.compile(r"[^A-Za-z0-9_-]")
_LABEL_SPECIAL = re.compile(r'[#"&<>\r\n]')


_PRIORITY_WIDTHS = {"P1": 4, "P2": 2, "P3": 1}


def _node_ids(terms: dict[str, Term]) -> tuple[dict[str, str], list[str]]:
    """A Mermaid id per record, plus the records whose id differs from their name."""
    ids: dict[str, str] = {}
    taken: set[str] = set()
    for qualified in sorted(terms):
        candidates = [_UNSAFE.sub("_", terms[qualified].term), _UNSAFE.sub("_", qualified)]
        # `end` closes a Mermaid subgraph, so it cannot name a node.
        pick = next((c for c in candidates if c and c.lower() != "end" and c not in taken), None)
        if pick is None:
            base, n = candidates[-1] or "node", 2
            pick = f"{base}_{n}"
            while pick in taken:
                n += 1
                pick = f"{base}_{n}"
        taken.add(pick)
        ids[qualified] = pick
    labelled = [q for q in sorted(ids) if ids[q] != terms[q].term]
    return ids, labelled


def label(name: str) -> str:
    """Quote Mermaid label delimiters and preserve special characters as entities."""
    return _LABEL_SPECIAL.sub(lambda match: f"#{ord(match[0])};", name)


def _accessible(unique: list[tuple[str, str, str]], start: Term | None, callers: bool,
                priorities: dict[str, str]) -> list[str]:
    """`accTitle` and `accDescr` lines naming the selection and summarizing what it shows."""
    if start is None:
        title = "Composition graph"
    else:
        title = f"{'Callers' if callers else 'Dependencies'} of {start.qualified}"
    if unique:
        records = len({q for source, target, _ in unique for q in (source, target)})
        kinds = sorted({kind for _, _, kind in unique})
        named = kinds[0] if len(kinds) == 1 else ", ".join(kinds[:-1]) + f" and {kinds[-1]}"
        edges = "edge" if len(unique) == 1 else "edges"
        description = f"{records} records joined by {len(unique)} {named} {edges}."
    else:
        description = "No edges selected."
    if priorities:
        description += " Priorities: " + ", ".join(f"{q} ({p})" for q, p in priorities.items()) + "."
    return [f"  accTitle: {single_line(title)}", f"  accDescr: {single_line(description)}"]


def single_line(text: str) -> str:
    return " ".join(text.split())


Address = Callable[[Term], "str | None"]


def addresses(repo: str | None, root: Path) -> Address:
    """Where a record's file opens on GitHub, for `click` lines.

    The address is absolute, on the default branch of `repo` (`owner/name`): GitHub draws a
    diagram in a frame on another host, where a relative path leaves the repository. A record
    has no address without `repo`, in another repository, or outside `root`.
    """
    base = root.resolve()

    def address(term: Term) -> str | None:
        file = term.file.resolve()
        if not repo or term.repository is not None or not file.is_relative_to(base):
            return None
        return f"https://github.com/{repo}/blob/HEAD/{quote(file.relative_to(base).as_posix(), safe='/')}"
    return address


def render(edges: list[Edge], start: Term | None = None, callers: bool = False,
           address: Address | None = None) -> list[str]:
    """A flowchart of `edges`: nodes and edges sorted, duplicates dropped.

    `accTitle` names the selection from `start` and `callers`; `accDescr` counts its
    records and edges. The edge kind labels an arrow only when the selection mixes kinds.
    A record that `address` gives an address gets a `click` line, so its node opens its file.
    """
    terms = {t.qualified: t for e in edges for t in (e.source, e.target)}
    ids, labelled = _node_ids(terms)
    unique = sorted({(e.source.qualified, e.target.qualified, e.kind) for e in edges})
    mixed = len({kind for _, _, kind in unique}) > 1
    priorities = {q: terms[q].priority for q in sorted(terms) if terms[q].priority in _PRIORITY_WIDTHS}
    lines = ["flowchart LR", *_accessible(unique, start, callers, priorities)]
    lines += [f'  {ids[q]}["{label(q)}"]' for q in labelled]
    for source, target, kind in unique:
        arrow = f"-->|{kind}|" if mixed else "-->"
        lines.append(f"  {ids[source]} {arrow} {ids[target]}")
    for priority in sorted(set(priorities.values())):
        lines.append(f"  classDef priority{priority} stroke-width:{_PRIORITY_WIDTHS[priority]}px")
    for q, priority in priorities.items():
        lines.append(f"  class {ids[q]} priority{priority}")
    if address is not None:
        lines += [f'  click {ids[q]} "{url}"' for q in sorted(terms) if (url := address(terms[q]))]
    return lines


def _selection(attrs: dict[str, str]) -> str:
    """What is wrong with a graph marker's attributes, or the empty string."""
    if attrs.get("view") == "states":
        return "" if attrs.keys() == {"view", "target"} else "view=states takes exactly one target="
    if "view" in attrs and attrs != {"view": "schema"}:
        return "view=schema must be the only selection"
    if "depth" in attrs and not (attrs["depth"].isdigit() and int(attrs["depth"]) > 0):
        return "depth must be a positive integer"
    return ""


GRAPH = Marker("graph", "W009", "graph marker", ("target", "kind", "depth", "callers", "view"),
               flags=("callers",), validate=_selection)


def _fenced(block: Block) -> tuple[list[str], int, str]:
    """The mermaid fence's lines, its opening fence's line, and why it cannot be read."""
    lines = block.body
    first = next((n for n, text in enumerate(lines) if text.strip()), None)
    opening = FENCE.match(lines[first]) if first is not None else None
    if first is None or not opening or opening["info"].strip() != "mermaid":
        return [], 0, "the marker must enclose a fenced mermaid block"
    tail = next((n for n in range(first + 1, len(lines)) if closes(lines[n], opening["mark"])), None)
    if tail is None or any(text.strip() for text in lines[tail + 1:]):
        return [], 0, "the marker must enclose exactly one fenced mermaid block"
    return lines[first + 1:tail], block.line + first + 1, ""


def command(attrs: dict[str, str]) -> str:
    """The `ubiq graph` invocation that prints a marker's expected block."""
    if attrs.get("view") == "schema":
        return "ubiq schema-diagram"
    if attrs.get("view") == "states":
        return f"ubiq state-diagram {shlex.quote(attrs['target'])}"
    parts = ["ubiq graph"]
    if "target" in attrs:
        parts.append(shlex.quote(attrs["target"]))
    parts += [f"--kind {shlex.quote(k)}" for k in attrs.get("kind", "").split(",") if k]
    if "depth" in attrs:
        parts.append(f"--depth {attrs['depth']}")
    if "callers" in attrs:
        parts.append("--callers")
    return " ".join(parts + ["--format mermaid"])


def check(docs: list[Path],
          generate: Callable[[dict[str, str]], list[str]]) -> list[Diagnostic]:
    """W009 for each marked block that is unreadable or differs from the generated one.

    `generate` returns the lines selected by the marker, or raises LookupError.
    """
    def stale(block: Block) -> tuple[str, int] | None:
        body, line, problem = _fenced(block)
        if problem:
            return f"{GRAPH.label}: {problem}", block.line
        if [s.rstrip() for s in body] == generate(block.attrs):
            return None
        message = ("graph block differs from the records — run `ubiq graph --write`, or replace it "
                   f"with the output of `{command(block.attrs)}`")
        return message, line

    return GRAPH.check(docs, stale)


def rewrite(docs: list[Path], generate: Callable[[dict[str, str]], list[str]]) -> dict[Path, str]:
    """The new text of each document that holds a block `check` calls stale.

    A readable block keeps the blank lines around its fence. A block with no fence gets one.
    A block whose marker is wrong or whose selection cannot be drawn is left for `check`.
    """
    written: dict[Path, str] = {}
    for path in docs:
        text = original = path.read_text(encoding="utf-8")
        for block in reversed(GRAPH.parse(text)):
            if block.problem or not block.end:
                continue
            try:
                expected = generate(block.attrs)
            except LookupError:
                continue
            body, line, problem = _fenced(block)
            if not problem and [s.rstrip() for s in body] == expected:
                continue
            if problem:
                if any(s.strip() for s in block.body):
                    continue  # something else is between the markers: a person decides
                lines = ["```mermaid", *expected, "```"]
            else:
                first = line - block.line - 1          # index in block.body of the opening fence
                tail = first + len(body) + 1
                lines = [*block.body[:first + 1], *expected, *block.body[tail:]]
            text = replace(text, block, lines)
        if text != original:
            written[path] = text
    return written
