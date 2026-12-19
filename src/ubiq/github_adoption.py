"""Adopt a hand edit on GitHub as a frontmatter patch: `ubiq sync --from github` (decision 0022).

GitHub issues stay a view of the records. The baseline is the records at `--base` (default
`origin/main`), which the last `ubiq sync github --apply` mirrored, so a mirrored fact that
differs from them on GitHub is an edit made there (`sync.github_edits`). The run adopts it
into the working tree's record when that record still has the value from the base. When the
record changed too, the run names both and writes nothing, as decision 0021's conflict rule
says. When the working tree already holds GitHub's value, there is nothing to adopt.

Each edit maps back through the `FACTS` entry that mirrors it (`sync.ADOPTED`):

- a priority label: the item's `priority`, on its own line or its plan step or criterion;
- blocked-by links: a plan step's `requires`, each blocker named by the step it tracks;
- the parent of a sub-issue: the `part_of` of a record that sets one.

An edit that no field can hold, such as two priority labels or a blocker that tracks no step,
is listed as not adopted. The run follows the writing-command rule: a dry run prints the diff
and exits 1 when there is one, and `--write` writes the working tree. Nothing commits it.
"""
from __future__ import annotations

import sys
from collections.abc import Callable, Mapping, Sequence
from functools import partial
from pathlib import Path
from typing import Any

from . import xref
from .baseline import Problem
from .config import load_config
from .field_edits import Edited, Edits, assign
from .index import Index
from .schemas import record_files, schema_files
from .tracking.github import GitHub, Transport, read_workers, urllib_transport
from .tracking.sync import (
    Desired,
    GitHubEdit,
    PlanOptions,
    SyncError,
    SyncOptions,
    desired_from_config,
    github_edits,
    read_issues,
    revision_root,
)
from .view_edits import ENTRIES, conclude, regenerate, set_requires, set_scalar
from .writes import Change, relative

DEFAULT_BASE = "origin/main"
# The key of an item's ident that names its entry, and the mapping that holds the entry.
SECTIONS = {noun: section for section, noun in ENTRIES.items()}


def _record_file(index: Index, item: Desired) -> tuple[Path, dict[str, Any], str] | None:
    """The path, frontmatter data and frontmatter text of the one file of the record an item belongs
    to: a file of its kind whose `name` is the item's record name, or for a `record` item any bound
    file; None when no file or several are."""
    kind, name = next(iter(item.ident.items()))
    files = ([(f.path, f.data, f.text) for f in schema_files(index)] if kind == "record"
             else [(f.path, f.data, f.frontmatter) for f in record_files(index, kind)])
    found = {path.resolve(): (path, data, text) for path, data, text in files if data.get("name") == name}
    return next(iter(found.values())) if len(found) == 1 else None


def _where(item: Desired) -> tuple[str, str, str]:
    """The name of the record an item belongs to, and the section and key of its entry ('' for none)."""
    names = list(item.ident.items())
    name = names[0][1]
    if len(names) == 1:
        return name, "", ""
    noun, key = names[1]
    return name, SECTIONS[noun], key


def _patch(edit: GitHubEdit, now: Desired, index: Index, path: Path, names: Mapping[int, str],
           trackers: Mapping[int, Mapping[str, str]], step_requires: Sequence[str]) -> Callable[[str], Edited] | str:
    """The edit of the record file at `path` that adopts `edit`, or why none can."""
    _, section, key = _where(now)
    if edit.github is None:
        return f"GitHub has no single {edit.field} for #{edit.issue}"
    if edit.field == "priority":
        return (partial(set_scalar, section=section, key=key, name="priority", value=edit.github) if key
                else assign(index, path, "priority", edit.github))
    if edit.field == "part_of":
        if now.kind != "record":
            return f"the parent of {'/'.join(now.ident.values())} comes from its record's structure, not part_of"
        if edit.github not in names:
            return f"#{edit.github} is the issue of no record"
        return assign(index, path, "part_of", names[edit.github])
    if now.kind != "plan-step":
        return f"only a plan step's requires is adopted, not that of {'/'.join(now.ident.values())}"
    plan = now.ident["plan"]

    def ref(n: int) -> str | None:
        tracker = trackers.get(n, {})
        if "step" not in tracker:
            return None
        return tracker["step"] if tracker["plan"] == plan else f"{tracker['plan']}/{tracker['step']}"

    blockers = set(edit.github)
    named = {n: ref(n) for n in blockers}
    if missing := sorted(n for n, name in named.items() if name is None):
        return f"#{', #'.join(map(str, missing))} tracks no plan step"
    tracked = {name: {n for n, t in trackers.items() if ref(n) == name} for name in step_requires}
    # Keep each value GitHub still links, and each that links nothing (a step without an issue).
    values = [v for v in step_requires if not tracked[v] or tracked[v] & blockers]
    values += [name for n, name in sorted(named.items()) if name is not None and name not in values]
    return partial(set_requires, step=key, values=values)


def plan_adoption(root: Path, base: str, github: GitHub) -> tuple[list[Change], list[Problem], list[str]]:
    """The changes one `ubiq sync --from github --write` makes, the conflicts that stop it, and
    the edits on GitHub it does not adopt."""
    with revision_root(root, base) as snapshot:
        before = desired_from_config(load_config(snapshot))
    cfg = load_config(root)
    index = Index(cfg)
    now = desired_from_config(cfg, index=index)
    names: dict[int, set[str]] = {}
    for bound in schema_files(index):
        if type(bound.data.get("issue")) is int and isinstance(bound.data.get("name"), str):
            names.setdefault(bound.data["issue"], set()).add(bound.data["name"])
    parents = {n: next(iter(named)) for n, named in names.items() if len(named) == 1}
    issues = read_issues(github, before)
    options = PlanOptions()
    found, trackers = github_edits(before, issues, options)
    if any(edit.field == "part_of" for edit in found):
        # A sub-issue may have moved under the issue of any record: read the sub-issues of each.
        issues = github.with_sub_issues(issues, [i["number"] for i in issues
                                                 if i["number"] in parents and "sub_issues" not in i])
        found, trackers = github_edits(before, issues, options)
    current, _ = github_edits(now, issues, options)
    pending = {(tuple(e.item.ident.items()), e.field, e.issue): e for e in current}
    problems: list[Problem] = []
    notes: list[str] = []
    edits: dict[Path, Edits] = {}
    adopted: dict[tuple[Any, ...], GitHubEdit] = {}
    for edit in found:
        ident = tuple(edit.item.ident.items())
        mine = pending.get((ident, edit.field, edit.issue))
        if mine is None:
            continue  # the working tree already holds what GitHub says
        item, where = mine.item, "/".join(mine.item.ident.values())
        _, section, key = _where(item)
        if (ident, edit.field) in adopted:
            if adopted[ident, edit.field].github != edit.github:
                notes.append(f"not adopted: {edit.field} of {where}: #{adopted[ident, edit.field].issue} and "
                             f"#{edit.issue} on GitHub disagree")
            continue
        adopted[ident, edit.field] = edit
        record = _record_file(index, item)
        if record is None:
            notes.append(f"not adopted: {edit.field} of {where} on #{edit.issue}: no one record file holds it")
            continue
        path, data, frontmatter = record
        entry = (section, key, edit.field) if key else (edit.field,)
        if mine.record != edit.record:
            problems.append(Problem(path, xref.line_of(frontmatter, entry) or 1, (
                f"conflict: {edit.field} of {where} changed in {relative(path, root)} since {base}, and "
                f"#{edit.issue} on GitHub changed it to {_shown(edit.github)}; make one match the other, then run again")))
            continue
        step_requires = list(data["steps"][key].get("requires", [])) if item.kind == "plan-step" else []
        patch = _patch(edit, item, index, path, parents, trackers, step_requires)
        if isinstance(patch, str):
            notes.append(f"not adopted: {edit.field} of {where} on #{edit.issue}: {patch}")
            continue
        edits.setdefault(path, Edits()).fields.append((f"set {'.'.join(entry)} of {where}", patch))
    if problems:
        return [], problems, notes
    texts: dict[Path, str] = {}
    for path, edit_set in sorted(edits.items()):
        texts[path], failed = edit_set.apply(path.read_text(encoding="utf-8"))
        problems.extend(Problem(path, 1, f"cannot {description} in place ({reason}); do it by hand")
                        for description, reason in failed)
    if problems or not texts:
        return [], problems, notes
    changes, problems = regenerate(root, texts)
    return changes, problems, notes


def _shown(value: Any) -> str:
    """GitHub's value as a message names it."""
    if isinstance(value, tuple):
        return f"blocked by {', '.join(f'#{n}' for n in value)}" if value else "blocked by nothing"
    return f"#{value}" if isinstance(value, int) else str(value)


def cmd_adopt(args: Any, transport: Transport = urllib_transport, pause: float = 1.0) -> int:
    """`ubiq sync --from github`: print (default) or `--write` the frontmatter patch that adopts GitHub's edits."""
    options = SyncOptions.from_args(args)
    root = Path(options.root).resolve()
    try:
        cfg = load_config(root)
        repo = options.repo or (cfg.sync.repo if cfg.sync else '') or options.default_repo
        if cfg.sync is None or not repo:
            print("error: --from github needs a sync section with a repo in ubiq.yaml", file=sys.stderr)
            return 2
        github = GitHub(repo, options.token, transport, pause, read_workers(options.workers))
        changes, problems, notes = plan_adoption(root, getattr(args, "base", None) or DEFAULT_BASE, github)
    except (SyncError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:  # URLError and HTTPError are OSErrors.
        print(f"error: cannot read the issues of {repo}: {exc}", file=sys.stderr)
        return 2
    for note in notes:
        print(note, file=sys.stderr)
    return conclude(root, changes, problems, args.write, "ubiq sync --from github")
