"""A plan step's `moved_from`: the step it was before it moved from another plan or was renamed.

`moved_from: {plan, step, reason, description}` is declared once, on the step that moved. The
schema annotates `plan` with `x-ubiq-ref`, so a missing plan is E006 at the field's line
(schemas.py), and `ubiq related plan:<old> --edge moved_from` lists the steps that left it.
`move_diagnostics` checks the move from the old plan's end (E009): the old plan no longer has
the step, `renamed` stays in its own plan while the other reasons leave it, a plan that was
`merged` into another is `done` or `abandoned`, and no two steps claim the same old step.

The sync reads `moved_from` too: the step adopts the issue it names in `issue`, so the old
step marker on that issue is no orphan, and `--apply` rewrites it to the step's own marker.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import xref
from .check import Diagnostic
from .records import FRONTMATTER_RE
from .schemas import record_files

if TYPE_CHECKING:
    from .index import Index

FIELD = "moved_from"
SAME_PLAN = "renamed"
CLOSED_STATUSES = ("done", "abandoned")


def moves(plan: Mapping[str, Any]) -> Iterable[tuple[str, Mapping[str, Any]]]:
    """(step, its `moved_from` mapping) for each step of `plan` that declares one."""
    steps = plan.get("steps")
    if not isinstance(steps, Mapping):
        return
    for step, spec in steps.items():
        if isinstance(spec, Mapping) and isinstance(spec.get(FIELD), Mapping):
            yield step, spec[FIELD]


def move_diagnostics(index: Index) -> list[Diagnostic]:
    """E009 for each `moved_from` that the old plan's end contradicts."""
    plans = [(file.path, file.data) for file in record_files(index, "plan", skip_unreadable=True)]
    by_name = {data["name"]: data for _, data in plans if isinstance(data.get("name"), str)}
    claimed: dict[tuple[str, str], str] = {}
    found: list[Diagnostic] = []
    for path, data in plans:
        name = data.get("name")
        for step, move in moves(data):
            old_plan, old_step, reason = move.get("plan"), move.get("step"), move.get("reason")
            if not (isinstance(name, str) and isinstance(old_plan, str) and isinstance(old_step, str)
                    and isinstance(reason, str)):
                continue  # the schema reports it (E009)
            line = _field_line(path, ("steps", step, FIELD))
            old = by_name.get(old_plan)
            if old is None:
                continue  # an unknown plan is E006
            here = f"{name}/{step}"
            if reason == SAME_PLAN and old_plan != name:
                found.append(Diagnostic("E009", f"step {here} is renamed from {old_plan}/{old_step}, but a "
                                                f"rename stays in its own plan; use split, merged, or rescoped",
                                        path, line))
            elif reason != SAME_PLAN and old_plan == name:
                found.append(Diagnostic("E009", f"step {here} is {reason} from its own plan; a step that "
                                                f"keeps its plan and changes its name is renamed", path, line))
            if isinstance(old.get("steps"), Mapping) and old_step in old["steps"]:
                found.append(Diagnostic("E009", f"step {here} moved from {old_plan}/{old_step}, which plan "
                                                f"{old_plan} still has; remove it there", path, line))
            if reason == "merged" and old.get("status") not in CLOSED_STATUSES:
                found.append(Diagnostic("E009", f"step {here} is merged from plan {old_plan}, whose status is "
                                                f"{old.get('status')!r}; a plan merged into another is done or "
                                                f"abandoned", path, line))
            first = claimed.setdefault((old_plan, old_step), here)
            if first != here:
                found.append(Diagnostic("E009", f"steps {first} and {here} both moved from "
                                                f"{old_plan}/{old_step}; one step takes its issue", path, line))
    return found


def _field_line(path: Path, keys: tuple[str, ...]) -> int:
    """The file line of the field at `keys` in the file's frontmatter (`xref.line_of`), or 0."""
    try:
        match = FRONTMATTER_RE.match(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return 0
    return xref.line_of(match.group(1), keys) if match else 0
