"""A Mermaid state diagram from the `states` and `transitions` in one record's frontmatter.

    states: [draft, review, done]
    transitions:
      - {from: draft, to: review, on: submit}
      - {from: review, to: done}

`.ubiq/schemas/state-machine.yaml` declares the shape (E009 where it is bound). Ubiq
checks what JSON Schema cannot: each transition names a declared state. It also reports
an empty state name or a missing `from` or `to`, so a record no schema checks cannot
draw a broken diagram.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import yaml

from .base import FRONTMATTER_RE
from .mermaid import label, single_line

if TYPE_CHECKING:
    from .index import Index


class Problem(LookupError):
    """Facts that cannot be drawn, with the record file and line that hold them."""

    def __init__(self, file: Path, line: int, message: str):
        super().__init__(f"{file}:{line}: {message}")
        self.file, self.line, self.message = file, line, message


def _value(node: yaml.Node | None, key: str) -> yaml.Node | None:
    if isinstance(node, yaml.MappingNode):
        return next((v for k, v in reversed(node.value) if k.value == key), None)
    return None


def _scalar(node: yaml.Node | None) -> str | None:
    return node.value if isinstance(node, yaml.ScalarNode) and node.value.strip() else None


def facts(path: Path, index: Index) -> tuple[list[str], list[tuple[str, str, str]], list[Problem]]:
    """The declared states, the transitions as (from, to, event), and every problem found.
    The record is read through `index`."""
    text = index.entry(path).text
    if not isinstance(text, str):
        raise Problem(path, 1, f"cannot read the record: {text}")
    match = FRONTMATTER_RE.match(text)
    if match is None:
        raise Problem(path, 1, "the record has no frontmatter")
    first = text.count("\n", 0, match.start(1)) + 1
    try:
        root = yaml.compose(match[1], Loader=yaml.SafeLoader)
    except yaml.YAMLError as exc:
        raise Problem(path, first, f"invalid YAML frontmatter: {str(exc).splitlines()[0]}") from exc
    states_node, transitions_node = _value(root, "states"), _value(root, "transitions")
    if not isinstance(states_node, yaml.SequenceNode):
        raise Problem(path, first, "frontmatter needs a `states` list")
    if not isinstance(transitions_node, yaml.SequenceNode):
        raise Problem(path, first, "frontmatter needs a `transitions` list")
    problems: list[Problem] = []
    states: list[str] = []
    for node in states_node.value:
        name = _scalar(node)
        if name is None:
            problems.append(Problem(path, node.start_mark.line + first, "a state must be a nonempty name"))
        elif name not in states:
            states.append(name)
    transitions: list[tuple[str, str, str]] = []
    for node in transitions_node.value:
        line = node.start_mark.line + first
        ends = {}
        for key in ("from", "to"):
            end = _value(node, key)
            name = _scalar(end)
            if end is None or name is None:
                problems.append(Problem(path, line, f"a transition needs a `{key}` state"))
            elif name not in states:
                problems.append(Problem(path, end.start_mark.line + first,
                                        f"transition {key} undeclared state {name!r}"))
            ends[key] = name
        event = _value(node, "on")
        transitions.append((ends["from"] or "", ends["to"] or "", _scalar(event) or ""))
    return states, transitions, problems


def render(path: Path, qualified: str, index: Index) -> list[str]:
    """The `stateDiagram-v2`: states and transitions in declared order, repeats dropped.
    The record is read through `index`.

    Raises the first `Problem` when a transition names an undeclared state.
    """
    states, transitions, problems = facts(path, index)
    if problems:
        raise problems[0]
    unique = list(dict.fromkeys(transitions))
    ids = {state: f"S{i}" for i, state in enumerate(states, 1)}
    noun = "transition" if len(unique) == 1 else "transitions"
    lines = ["stateDiagram-v2", f"  accTitle: {single_line(f'States of {qualified}')}",
             f"  accDescr: {len(states)} states and {len(unique)} {noun}."]
    lines += [f'  state "{label(state)}" as {ids[state]}' for state in states]
    for source, target, event in unique:
        text = f" : {single_line(label(event))}" if event else ""
        lines.append(f"  {ids[source]} --> {ids[target]}{text}")
    return lines
