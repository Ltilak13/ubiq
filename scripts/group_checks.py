"""Check or rewrite each `checks:` list of this repository's records into block groups.

Usage: group_checks.py (--check | --write). Ubiq reads a group however it is written
(decision 0042), and `ubiq check` reports a test cited as a node id string or one file's
tests in two entries. This repository also writes every group as a block list, one test
name per line, even a group of one, so adding or removing a test changes one line of the
diff. Parsed YAML can't tell a block list from a flow list, so this script reads the text.

`--check` prints `FILE:LINE: message` for each `checks:` list in the frontmatter of a
git-tracked Markdown file that has a group written as a flow list, a test written as a
node id string, or one file's tests in more than one entry, and exits 1 when there is one.
`--write` rewrites those lists in place: one block group per test file, in the order each
file first appears, each formal citation unchanged in its place, and nothing else in the
file changed. It leaves a list with a comment in it to a person, and exits 1 for it.
Run `--write` after merging `main` into a branch whose records cite tests.
"""

import argparse
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from ubiq.proof import is_test

ROOT = Path(__file__).resolve().parents[1]
COMMAND = "scripts/group_checks.py --write"


@dataclass
class Item:
    """One entry of a `checks:` block list: its first line (0-based) and its lines' text."""
    start: int
    lines: list[str]
    value: Any = None


@dataclass
class Checks:
    """One `checks:` key of a frontmatter: the lines `start` to `end` (0-based, end excluded)."""
    start: int
    end: int
    indent: str
    flow: list[Any] | None = None
    items: list[Item] = field(default_factory=list)
    comment: bool = False


def _depth(text: str) -> int:
    return len(text) - len(text.lstrip())


def _frontmatter(lines: list[str]) -> int:
    """The index of the line that closes the frontmatter, or 0 when there is none."""
    if not lines or lines[0].rstrip("\r\n") != "---":
        return 0
    return next((at for at in range(1, len(lines)) if lines[at].rstrip("\r\n") == "---"), 0)


def _lists(lines: list[str]) -> list[Checks]:
    """Each `checks:` list in the frontmatter of a file's lines."""
    end, found, at = _frontmatter(lines), [], 1
    while at < end:
        text = lines[at].rstrip("\r\n")
        key, _, inline = text.lstrip().partition(":")
        if key != "checks" or not text.lstrip().startswith("checks:"):
            at += 1
            continue
        block = Checks(at, at + 1, text[:_depth(text)])
        if inline.strip():
            value = yaml.safe_load(inline)
            block.flow = value if isinstance(value, list) else None
            found.append(block)
            at += 1
            continue
        stop = at + 1
        while stop < end:
            line = lines[stop].rstrip("\r\n")
            deeper = _depth(line) > len(block.indent)
            if not line.strip() or not (deeper or (_depth(line) == len(block.indent) and line.lstrip().startswith("- "))):
                break
            stop += 1
        block.end = stop
        inner = -1
        for number in range(at + 1, stop):
            line = lines[number].rstrip("\r\n")
            if line.lstrip().startswith("#") or " #" in line:
                block.comment = True
                continue
            if line.lstrip().startswith("- ") and inner in (-1, _depth(line)):
                inner = _depth(line)
                block.items.append(Item(number, [line]))
            elif block.items:
                block.items[-1].lines.append(line)
        for item in block.items:
            parsed = yaml.safe_load("\n".join(line[inner:] for line in item.lines))
            item.value = parsed[0] if isinstance(parsed, list) and len(parsed) == 1 else None
        found.append(block)
        at = stop
    return found


def _group(value: Any) -> tuple[str, list[str]] | None:
    """(test file, names) when `value` is one group, else None."""
    if not isinstance(value, dict) or len(value) != 1:
        return None
    [(key, names)] = value.items()
    if isinstance(key, str) and isinstance(names, list) and names and all(isinstance(name, str) for name in names):
        return key, names
    return None


def _cites(value: Any) -> tuple[str, list[str]] | None:
    """(test file, names) for a group or a node id string, else None."""
    if isinstance(value, str) and is_test(value):
        path, name = value.split("::", 1)
        return path, [name]
    return _group(value)


def _block_problems(block: Checks) -> list[tuple[int, str]]:
    """(line, message) for each way `block` is not in block groups, lines counted from 1."""
    if block.flow is not None:
        return [(block.start + 1, "checks is a flow list; write one entry per line")] if block.flow else []
    found: list[tuple[int, str]] = []
    first: dict[str, int] = {}
    for item in block.items:
        line, value = item.start + 1, item.value
        if isinstance(value, str) and is_test(value):
            path = value.split("::", 1)[0]
            found.append((line, f"{value} is a string; cite it in the group of {path}"))
            first.setdefault(path, line)
            continue
        group = _group(value)
        if group is None:
            continue
        path = group[0]
        if not item.lines[0].rstrip().endswith(":"):
            found.append((line, f"the group of {path} is a flow list; write one test name per line"))
        if path in first:
            found.append((line, f"{path} is in more than one entry; put its tests in the group at line {first[path]}"))
        first.setdefault(path, line)
    if found and block.comment:
        found.append((block.start + 1, "checks has a comment, so --write leaves it; regroup it by hand"))
    return found


def problems(text: str) -> list[tuple[int, str]]:
    """(line, message) for each way a `checks:` list in the frontmatter of `text` is not in block groups."""
    return [problem for block in _lists(text.splitlines(keepends=True)) for problem in _block_problems(block)]


def _scalar(text: str) -> str:
    """`text` as a YAML scalar: plain when YAML reads it back unchanged, else quoted."""
    try:
        plain = yaml.safe_load(f"- {text}") == [text]
    except yaml.YAMLError:
        plain = False
    return text if plain else json.dumps(text)


def _canonical(block: Checks, newline: str) -> list[str]:
    """The lines of `block` rewritten into block groups, its key line included."""
    entries: list[tuple[Any, list[str]]] = [(item.value, item.lines) for item in block.items]
    item_indent = block.indent + "  "
    if block.flow is not None:
        entries = [(value, []) for value in block.flow]
    elif block.items:
        item_indent = block.items[0].lines[0][:_depth(block.items[0].lines[0])]
    groups: dict[str, list[str]] = {}
    order: list[str | list[str]] = []
    for value, lines in entries:
        cites = _cites(value)
        if cites is None:
            order.append(lines or [f"{item_indent}- {_scalar(str(value))}"])
            continue
        path, names = cites
        if path not in groups:
            groups[path] = []
            order.append(path)
        groups[path].extend(names)
    out = [f"{block.indent}checks:"]
    for entry in order:
        if isinstance(entry, list):
            out += entry
        else:
            out.append(f"{item_indent}- {_scalar(entry)}:")
            out += [f"{item_indent}    - {_scalar(name)}" for name in groups[entry]]
    return [line + newline for line in out]


def regroup(text: str) -> str:
    """`text` with each `checks:` list of its frontmatter in block groups; a list that is
    already in block groups, or has a comment, and every other line are kept as they are."""
    lines = text.splitlines(keepends=True)
    newline = "\r\n" if lines and lines[0].endswith("\r\n") else "\n"
    for block in reversed(_lists(lines)):
        if _block_problems(block) and not block.comment:
            lines[block.start:block.end] = _canonical(block, newline)
    return "".join(lines)


def tracked(root: Path) -> list[str]:
    """The git-tracked Markdown files under `root`, relative to it."""
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "*.md"],
                            capture_output=True, text=True, check=True).stdout
    return sorted(name for name in listed.split("\0") if name)


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="report each checks list not in block groups")
    mode.add_argument("--write", action="store_true", help="rewrite each such list in place")
    args = parser.parse_args(argv)
    stale = 0
    for name in tracked(root):
        path = root / name
        text = path.read_text(encoding="utf-8")
        if args.write:
            new = regroup(text)
            if new != text:
                path.write_text(new, encoding="utf-8")
                print(f"{name}: regrouped")
            text = new
        for block in _lists(text.splitlines(keepends=True)):
            found = _block_problems(block)
            stale += bool(found)
            for line, message in found:
                print(f"{name}:{line}: {message}")
    if stale:
        lists = "checks list is" if stale == 1 else "checks lists are"
        print(f"{stale} {lists} not in block groups; " + ("regroup by hand" if args.write else f"run {COMMAND}"))
        return 1
    if args.check:
        print("every checks list is in block groups")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
