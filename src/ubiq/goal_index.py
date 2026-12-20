"""The generated list of goal records in the goals README.

The block between `INDEX_START` and `INDEX_END` lists each goal record as a relative link, with
its status and its `summary`, so a reader on GitHub can reach every goal from the README.
`ubiq maps --write` rewrites it and `ubiq check` reports a stale block as E009 at the marker. A
README without a block opts out: nothing is generated or reported for it.
"""
from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .base import Diagnostic
from .blocks import Pair
from .index import Index
from .readme_lists import HEADER, ReadmeList, Rewrite
from .schemas import RecordFile, record_files

INDEX = Pair("ubiq-goals")
INDEX_START = INDEX.start
INDEX_END = INDEX.end
LIST = ReadmeList("goal", "goal", INDEX)

HEADING = re.compile(r"#\s+(?:Goal:\s*)?(\S.*?)\s*#*\s*$")


def heading_title(file: RecordFile) -> str:
    """The goal's first Markdown heading without its `Goal:` prefix, first letter capitalized;
    the record's name when the body has none."""
    fenced = False
    for line in file.text.removeprefix(file.frontmatter).splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        elif not fenced and (found := HEADING.fullmatch(line)):
            title = found.group(1)
            return title[0].upper() + title[1:]
    return str(file.data.get("name", file.path.stem))


def load_goals(index: Index) -> list[dict[str, Any]]:
    """Each readable goal record's name, title, status, summary, and file, in path order."""
    return [{"name": str(file.data.get("name", file.path.stem)), "title": heading_title(file),
             "status": str(file.data.get("status", "-")), "summary": file.data.get("summary", "-"),
             "file": file.path}
            for file in record_files(index, "goal", skip_unreadable=True)]


def index_rows(goals: Sequence[Mapping[str, Any]], directory: Path) -> list[str]:
    """The lines between the markers: one row per goal, linked relative to `directory`."""
    rows = [HEADER, "",
            "| Goal | Status | Owns |", "| --- | --- | --- |"]
    for g in goals:
        target = os.path.relpath(g["file"], directory).replace(os.sep, "/")
        rows.append(f"| [{g['title']}]({target}) | {g['status']} | {g['summary']} |")
    return rows


def index_path(index: Index) -> Path | None:
    """The README beside the goal records, which holds the generated block; None when no
    `sync.records` glob selects a goal."""
    return LIST.path(index)


def render_index(text: str, goals: Sequence[Mapping[str, Any]], directory: Path) -> str | None:
    """`text` with its block's lines replaced, or None when it does not have exactly one readable block."""
    return LIST.render(text, index_rows(goals, directory))


def goal_index_diagnostics(index: Index) -> list[Diagnostic]:
    """E009 when the goals README has a generated list that differs from the records."""
    return LIST.stale(index, load_goals(index), index_rows)


def generated(index: Index) -> list[Rewrite]:
    """The goals README and how `ubiq maps` rewrites its generated list; none without goal records
    or without a block in the README, which opts out."""
    return LIST.generated(index, load_goals(index), index_rows)
