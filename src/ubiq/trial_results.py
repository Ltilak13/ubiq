"""The committed result of a trial, its freshness, and its grading
([decision 0023](../../docs/decisions/0023-trials-outside-ci.md)).

A trial runs outside CI and commits `docs/trials/NAME.result.json` beside its record:

    {"version": 1, "trial": "NAME", "commit": "<40 hex digits>",
     "agent": {"command": "...", "model": "..."},
     "inputs": {"trial": "<sha256>", "persona": "...", "skill": "...", "fixture": "...",
                "docs": "...", "key": "..."},
     "runs": [{"task": "TASK", "run": 1, "output": {...}, "verdict": "pass"}]}

`inputs` holds one digest for each input the trial depends on: the trial record, the persona,
the files of the skill, the fixture, the docs the persona may read, and the answer key of a `key`
grader. A result is fresh while every digest equals the digest of the input now. A `check` run's
output is `{"files": {path: text}}`, the files the agent wrote into a copy of the fixture, and a
`key` run's output is `{"answers": {question: answer}}`.

`ubiq check` reads only this file. It reports E023 for a criterion whose trial has no result, for
a result that cannot be read, and for a fresh result whose recorded verdict differs from grading its
output again, and W029 for a stale result. No ubiq command starts an agent or calls a model.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any

from .base import Diagnostic, display_path
from .index import Index
from .proof import TRIALS
from .schemas import RecordFile
from .trials import GOAL_NS, PERSONA_NS, TRIAL_NS, namespace_files

RESULT_SUFFIX = ".result.json"
VERSION = 1
SKIPPED_DIRECTORIES = ("__pycache__", ".git")


# Whether the repository at a path has no schema error: `build.schema_clean`. It is passed in
# because `build` calls this module when it checks a repository.
Clean = Callable[[Path], bool]


def result_path(trial: Path) -> Path:
    """The result file of the trial record at `trial`: `NAME.result.json` beside it."""
    return trial.with_suffix(RESULT_SUFFIX)


def digest(root: Path, paths: Iterable[Path]) -> str:
    """The SHA-256 of the files at `paths`: one line of repository path and content digest for each,
    in path order, so renaming or editing a file changes it."""
    top = root.resolve()
    lines = sorted(f"{display_path(path, top, resolve=True)}\0{hashlib.sha256(path.read_bytes()).hexdigest()}"
                   for path in set(paths))
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def _files_under(directory: Path) -> list[Path]:
    return [path for path in sorted(directory.rglob("*"))
            if path.is_file() and not set(path.relative_to(directory).parts) & set(SKIPPED_DIRECTORIES)]


def input_digests(index: Index, trial: RecordFile) -> dict[str, str] | None:
    """The digest of each input of `trial`, or None when an input is missing (E006 and E022 report it)."""
    root = index.config.root
    data = trial.data
    persona = next((f for f in namespace_files(index, PERSONA_NS) if f.data.get("name") == data.get("persona")), None)
    skill = next((f for f in namespace_files(index, "skill") if f.data.get("name") == data.get("skill")), None)
    fixture = root / str(data.get("fixture"))
    if persona is None or skill is None or not fixture.is_dir():
        return None
    reads = [path for pattern in persona.data.get("reads", []) if isinstance(pattern, str)
             for path in root.glob(pattern) if path.is_file()]
    inputs = {"trial": digest(root, [trial.path]), "persona": digest(root, [persona.path]),
              "skill": digest(root, _files_under(skill.path.parent)),
              "fixture": digest(root, _files_under(fixture)), "docs": digest(root, reads)}
    grader = data.get("grader")
    key = grader.get("key") if isinstance(grader, Mapping) else None
    if isinstance(key, str):
        if not (root / key).is_file():
            return None
        inputs["key"] = digest(root, [root / key])
    return inputs


def stale_inputs(recorded: Mapping[str, Any], current: Mapping[str, str]) -> list[str]:
    """The names of the inputs whose recorded digest differs from `current`, or that one side lacks."""
    return sorted(name for name in {*recorded, *current} if recorded.get(name) != current.get(name))


def grade(root: Path, trial: Mapping[str, Any], output: Any, clean: Clean) -> bool:
    """Whether one run passes, decided from `output` alone by the grader the trial declares."""
    grader = trial.get("grader")
    if not isinstance(grader, Mapping) or not isinstance(output, Mapping):
        return False
    if grader.get("kind") == "check":
        return _grade_check(root, str(trial.get("fixture")), output.get("files"), clean)
    if grader.get("kind") == "key":
        return _grade_key(root, grader, output.get("answers"))
    return False


def _grade_check(root: Path, fixture: str, files: Any, clean: Clean) -> bool:
    """Write `files` into a copy of the fixture and pass a copy that `ubiq check` reports no schema error for."""
    if not isinstance(files, Mapping) or not (root / fixture).is_dir():
        return False
    with tempfile.TemporaryDirectory(prefix="ubiq-trial-") as scratch:
        repo = Path(scratch).resolve() / "repo"
        shutil.copytree(root / fixture, repo)
        for name, text in files.items():
            target = (repo / str(name)).resolve()
            if not isinstance(text, str) or not target.is_relative_to(repo) or target == repo:
                return False
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        return clean(repo)


def _normal(value: Any) -> Any:
    """An answer in the form that two answers are compared in: text stripped and case folded, lists in order."""
    if isinstance(value, str):
        return value.strip().casefold()
    if isinstance(value, list):
        return sorted((_normal(item) for item in value), key=lambda item: json.dumps(item, sort_keys=True))
    if isinstance(value, Mapping):
        return {str(key): _normal(item) for key, item in value.items()}
    return value


def _grade_key(root: Path, grader: Mapping[str, Any], answers: Any) -> bool:
    """Pass a run whose answers equal the key's for at least `rate` of the key's questions."""
    try:
        key = json.loads((root / str(grader.get("key"))).read_text(encoding="utf-8"))["answers"]
    except (OSError, ValueError, KeyError, TypeError):
        return False
    rate = grader.get("rate")
    if not isinstance(key, Mapping) or not key or not isinstance(answers, Mapping) or not isinstance(rate, (int, float)):
        return False
    matched = sum(question in answers and _normal(answers[question]) == _normal(expected)
                  for question, expected in key.items())
    return matched / len(key) >= rate


def load(path: Path) -> dict[str, Any]:
    """The result at `path`. Raises ValueError, naming the problem, when it is not a result."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot be read ({exc})") from exc
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise ValueError(f"is not a trial result (version {VERSION})")
    if not isinstance(data.get("trial"), str) or not re.fullmatch(r"[0-9a-f]{40}", str(data.get("commit"))):
        raise ValueError("needs a `trial` name and a 40-digit `commit`")
    if not isinstance(data.get("inputs"), dict) or not all(isinstance(v, str) for v in data["inputs"].values()):
        raise ValueError("needs `inputs`, a digest for each input")
    if not isinstance(data.get("agent"), dict) or not all(isinstance(data["agent"].get(k), str)
                                                          for k in ("command", "model")):
        raise ValueError("needs `agent` with the `command` and `model` that ran it")
    runs = data.get("runs")
    if not isinstance(runs, list) or not all(
            isinstance(r, dict) and isinstance(r.get("task"), str) and isinstance(r.get("run"), int)
            and r.get("verdict") in ("pass", "fail") and "output" in r for r in runs):
        raise ValueError("needs `runs`, each with a `task`, a `run` number, an `output`, and a `verdict`")
    return data


def verdicts(trial: Mapping[str, Any], result: Mapping[str, Any], root: Path, clean: Clean) -> tuple[str | None, list[str]]:
    """(`passed`, `failed`, or None, problems) for a loaded `result` of `trial`.

    A task passes when at least `pass` of its runs pass. The outcome is None, with problems, when
    the result lacks a task or does not record each task `runs` times, or when a recorded verdict
    differs from grading its output again.
    """
    problems: list[str] = []
    wanted = trial.get("runs")
    passed = []
    for task in trial.get("tasks", []):
        name = task.get("name") if isinstance(task, Mapping) else None
        runs = [r for r in result["runs"] if r["task"] == name]
        if len(runs) != wanted:
            problems.append(f"task {name} records {len(runs)} runs, but the trial makes {wanted}")
            continue
        for run in runs:
            again = "pass" if grade(root, trial, run["output"], clean) else "fail"
            if again != run["verdict"]:
                problems.append(f"run {run['run']} of task {name} records verdict {run['verdict']}, "
                                f"but grading its output again gives {again}")
        passed.append(sum(r["verdict"] == "pass" for r in runs) >= trial.get("pass", 0))
    known = {task.get("name") for task in trial.get("tasks", []) if isinstance(task, Mapping)}
    problems += [f"run {r['run']} names task {r['task']}, which the trial does not have"
                 for r in result["runs"] if r["task"] not in known]
    if problems:
        return None, problems
    return ("passed" if all(passed) else "failed"), []


def _trials(index: Index) -> dict[str, RecordFile]:
    return {str(file.data.get("name")): file for file in namespace_files(index, TRIAL_NS)}


def _named_by(index: Index) -> dict[str, tuple[RecordFile, str]]:
    """Trial name -> (goal record, criterion label) for each criterion that names a trial."""
    found: dict[str, tuple[RecordFile, str]] = {}
    for goal in namespace_files(index, GOAL_NS):
        criteria = goal.data.get("criteria")
        for label, criterion in (criteria.items() if isinstance(criteria, Mapping) else ()):
            if isinstance(criterion, Mapping) and isinstance(criterion.get("trial"), str):
                found.setdefault(criterion["trial"], (goal, str(label)))
    return found


def diagnostics(index: Index, clean: Clean) -> list[Diagnostic]:
    """E023 and W029 for the trial results of `index`. A trial that no criterion names needs no
    result, but a result that exists is checked."""
    return _inspect(index, clean)[0]


def outcomes(index: Index, clean: Clean) -> dict[tuple[str, str], str]:
    """`(TRIALS, name)` -> `passed` or `failed` for each trial whose result is fresh, readable, and
    consistent with its output. A stale, missing, or inconsistent result decides nothing."""
    return _inspect(index, clean)[1]


def _inspect(index: Index, clean: Clean) -> tuple[list[Diagnostic], dict[tuple[str, str], str]]:
    root = index.config.root
    found: list[Diagnostic] = []
    decided: dict[tuple[str, str], str] = {}
    named = _named_by(index)
    for name, trial in _trials(index).items():
        path = result_path(trial.path)
        if not path.is_file():
            if name in named:
                goal, label = named[name]
                found.append(Diagnostic("E023", f"criterion {label} of {goal.data.get('name')} names trial {name}, "
                                                f"which has no result ({path.relative_to(root).as_posix()}); "
                                                f"run the trial and commit its result", goal.path,
                                        goal.line("criteria", label, "trial")))
            continue
        try:
            result = load(path)
        except ValueError as exc:
            found.append(Diagnostic("E023", f"result of trial {name} {exc}", path))
            continue
        if result["trial"] != name:
            found.append(Diagnostic("E023", f"result names trial {result['trial']}, but it sits beside trial {name}", path))
            continue
        current = input_digests(index, trial)
        if current is None:
            continue  # a missing input is E006 or E022 on the trial itself
        stale = stale_inputs(result["inputs"], current)
        if stale:
            found.append(Diagnostic("W029", f"result of trial {name} is stale: {', '.join(stale)} changed since "
                                            f"commit {result['commit'][:12]}; run the trial again", path))
            continue
        verdict, problems = verdicts(trial.data, result, root, clean)
        found += [Diagnostic("E023", f"result of trial {name}: {problem}", path) for problem in problems]
        if verdict is not None:
            decided[(TRIALS, name)] = "passed" if verdict == "passed" else "failed"
    return found, decided
