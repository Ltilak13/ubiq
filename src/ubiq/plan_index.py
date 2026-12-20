"""The generated list of plan records in the plans README.

The block between `INDEX_START` and `INDEX_END` lists each plan record as a relative link,
so a reader on GitHub can reach every plan from the README. `ubiq maps --write` rewrites it
and `ubiq check` reports a stale block as E009 at the marker. A README without a block opts
out: nothing is generated or reported for it.
"""
from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .base import Diagnostic
from .blocks import Pair
from .index import Index
from .readme_lists import HEADER, ReadmeList, Rewrite, nearest_folder
from .schemas import record_files

INDEX = Pair("ubiq-plans")
INDEX_START = INDEX.start
INDEX_END = INDEX.end
LIST = ReadmeList("plan", "plan", INDEX, nearest_folder)


def load_plans(index: Index) -> list[dict[str, Any]]:
    """Each readable plan record's name, status, issue, and file, in path order."""
    plans = []
    for file in record_files(index, "plan", skip_unreadable=True):
        plans.append({"name": str(file.data.get("name", file.path.stem)),
                      "status": str(file.data.get("status", "-")),
                                            "issue": file.data.get("issue"), "file": file.path})
    return plans


def index_rows(plans: Sequence[Mapping[str, Any]], directory: Path) -> list[str]:
    """The lines between the markers: one row per plan, linked relative to `directory`."""
    rows = [HEADER, "",
            "| Plan | Status | Issue |", "| --- | --- | --- |"]
    for p in plans:
        target = os.path.relpath(p["file"], directory).replace(os.sep, "/")
        issue = f"#{p['issue']}" if p["issue"] else "-"
        rows.append(f"| [{p['name']}]({target}) | {p['status']} | {issue} |")
    return rows


def index_path(index: Index) -> Path | None:
    """The README in the directory that holds every plan record, which holds the generated block;
    None when no `sync.records` glob selects a plan.

    Plans in subfolders, such as `done/`, do not move it: it is the nearest folder above all of them.
    """
    return LIST.path(index)


def render_index(text: str, plans: Sequence[Mapping[str, Any]], directory: Path) -> str | None:
    """`text` with its block's lines replaced, or None when it does not have exactly one readable block."""
    return LIST.render(text, index_rows(plans, directory))


def plan_index_diagnostics(index: Index) -> list[Diagnostic]:
    """E009 when the plans README has a generated list that differs from the records."""
    return LIST.stale(index, load_plans(index), index_rows)


def generated(index: Index) -> list[Rewrite]:
    """The plans README and how `ubiq maps` rewrites its generated list; none without plan records
    or without a block in the README, which opts out."""
    return LIST.generated(index, load_plans(index), index_rows)
