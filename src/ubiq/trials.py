"""Trial and persona records, and the checks that tie them to their goal criteria.

A trial (`docs/trials/NAME.md`, bound to `.ubiq/schemas/trial.yaml`) is an agent with a
persona that uses one of ubiq's skills on a fixture repository, decided by a grader. A goal
criterion that a trial proves names it in `trial`, as one proved by tests names `checks`
([decision 0023](../../docs/decisions/0023-trials-outside-ci.md)). Each file is validated by
its schema, and the schema's `x-ubiq-ref` fields report a missing goal, persona, skill, or
trial (E006). This module checks what a schema cannot see:

- the criterion a trial `proves` exists (E006), and names the trial back in its `trial` field (E022);
- the fixture, the answer key, and the files a persona may read exist (E022);
- a trial cannot require more passing runs than it makes (E022).
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from pathlib import Path

from .advances import criteria_of
from .base import Diagnostic
from .globs import GlobError
from .index import Index
from .records import DEFAULT_NS, normalize
from .schemas import RecordError, RecordFile

TRIAL_NS = "trial"
PERSONA_NS = "persona"
GOAL_NS = "goal"


def namespace_files(index: Index, namespace: str) -> Iterator[RecordFile]:
    """The readable records of the glossary rules in `namespace`, in path order. An unreadable
    record or pattern is skipped: `ubiq check` reports it (E005, E009)."""
    cfg = index.config
    paths: set[Path] = set()
    for rule in cfg.glossary:
        if normalize(rule.ns or DEFAULT_NS) != normalize(namespace):
            continue
        try:
            paths.update(rule.glob.walk(cfg.ignore, index=index))
        except GlobError:
            continue
    for path in sorted(paths):
        try:
            yield RecordFile.read(namespace, path, cfg.root, index)
        except RecordError:
            continue


def diagnostics(index: Index) -> list[Diagnostic]:
    """E006 and E022 for the trials and personas of `index`, read through it."""
    root = index.config.root
    found: list[Diagnostic] = []
    criteria = criteria_of(index, GOAL_NS)
    trials = {str(file.data.get("name")): file for file in namespace_files(index, TRIAL_NS)}
    for name, file in trials.items():
        found += _trial_diagnostics(file, name, root, criteria)
    for file in namespace_files(index, PERSONA_NS):
        for pattern in _texts(file.data.get("reads")):
            if not any(root.glob(pattern)):
                found.append(Diagnostic("E022", f"persona {file.data.get('name')} reads {pattern}, which matches "
                                                f"no file", file.path, file.line("reads")))
    for goal in namespace_files(index, GOAL_NS):
        found += _criterion_diagnostics(goal, trials)
    return found


def _trial_diagnostics(file: RecordFile, name: str, root: Path,
                       criteria: Mapping[str, set[str]]) -> list[Diagnostic]:
    data, found = file.data, []
    proves = data.get("proves")
    if isinstance(proves, Mapping):
        goal, label = proves.get("goal"), proves.get("criterion")
        if isinstance(goal, str) and goal in criteria and label not in criteria[goal]:
            found.append(Diagnostic("E006", f"proves: '{label}' names no criterion of {goal} "
                                            f"(expected a criterion)", file.path, file.line("proves", "criterion")))
    fixture = data.get("fixture")
    if isinstance(fixture, str) and not _inside(root, fixture, Path.is_dir):
        found.append(Diagnostic("E022", f"trial {name} names fixture {fixture}, which is no directory of "
                                        f"the repository", file.path, file.line("fixture")))
    grader = data.get("grader")
    key = grader.get("key") if isinstance(grader, Mapping) else None
    if isinstance(key, str) and not _inside(root, key, Path.is_file):
        found.append(Diagnostic("E022", f"trial {name} names answer key {key}, which is no file of "
                                        f"the repository", file.path, file.line("grader", "key")))
    runs, needed = data.get("runs"), data.get("pass")
    if isinstance(runs, int) and isinstance(needed, int) and needed > runs:
        found.append(Diagnostic("E022", f"trial {name} needs {needed} passing runs but makes {runs}",
                                file.path, file.line("pass")))
    return found


def _criterion_diagnostics(goal: RecordFile, trials: Mapping[str, RecordFile]) -> list[Diagnostic]:
    """E022 for a criterion whose `trial` is a trial that proves another criterion. A trial that
    does not exist is E006, reported by the schema's `x-ubiq-ref`."""
    found: list[Diagnostic] = []
    criteria = goal.data.get("criteria")
    for label, criterion in (criteria.items() if isinstance(criteria, Mapping) else ()):
        trial = criterion.get("trial") if isinstance(criterion, Mapping) else None
        proves = trials[trial].data.get("proves") if isinstance(trial, str) and trial in trials else None
        if isinstance(proves, Mapping) and (proves.get("goal"), proves.get("criterion")) != (
                goal.data.get("name"), label):
            found.append(Diagnostic("E022", f"criterion {label} names trial {trial}, which proves "
                                            f"{proves.get('goal')} {proves.get('criterion')}",
                                    goal.path, goal.line("criteria", label, "trial")))
    return found


def _texts(value: object) -> list[str]:
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _inside(root: Path, relative: str, test) -> bool:
    """Whether `relative` is a path inside `root` for which `test` holds."""
    path = (root / relative).resolve()
    return path.is_relative_to(root.resolve()) and test(path)
