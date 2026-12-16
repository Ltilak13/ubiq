"""The committed result of a trial, its freshness, and its grading
([decision 0023](../../docs/decisions/0023-trials-outside-ci.md)).

A trial runs outside CI and commits `docs/trials/NAME.result.json` beside its record:

    {"version": 1, "trial": "NAME", "commit": "<40 hex digits>",
     "agent": {"command": "...", "model": "..."},
     "inputs": {"trial": "<sha256>", "persona": "...", "skill": "...", "fixture": "...",
                "docs": "...", "key": "..."},
     "runs": [{"task": "TASK", "run": 1, "output": {...}, "verdict": "pass",
               "transcript": {"sha256": "<sha256>", "bytes": 1234}}]}

`inputs` holds one digest for each input the trial depends on: the trial record, the persona,
the files of the skill, the fixture, the docs the persona may read, and the answer key of a `key`
grader. A result is fresh while every digest equals the digest of the input now. A `check` run's
output is `{"files": {path: text}}`, the files the agent wrote into a copy of the fixture, and a
`key` run's output is `{"answers": {question: answer}}`. A run's `transcript` is the digest and the
size of what the agent command wrote to its standard output and error, which `scripts/run_trial.py`
records.

`ubiq check` reads only this file. It reports E023 for a criterion whose trial has no result, for
a result that cannot be read, including one whose run records no transcript, for a result whose
commit is not in the history of the checked commit, and for a fresh result whose recorded verdict
differs from grading its output again, and W029 for a stale result. The history and transcript checks
show that a result has the shape a run leaves and was made at a commit that exists. They cannot show
that an agent ran: the transcript is a digest, and anyone can write a digest. No ubiq command starts an agent or calls a model.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from fnmatch import fnmatch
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


def task_seed(trial: Mapping[str, Any], task: object) -> Mapping[str, str]:
    """The files that the task named `task` of `trial` seeds into the fixture, or none."""
    for item in trial.get("tasks", []):
        if isinstance(item, Mapping) and item.get("name") == task and isinstance(item.get("seed"), Mapping):
            return item["seed"]
    return {}


def task_expects(trial: Mapping[str, Any], task: object) -> tuple[str, ...]:
    """The file patterns that the task named `task` of `trial` requires the agent to write, or none."""
    for item in trial.get("tasks", []):
        if isinstance(item, Mapping) and item.get("name") == task and isinstance(item.get("expects"), list):
            return tuple(str(pattern) for pattern in item["expects"])
    return ()


def grade(root: Path, trial: Mapping[str, Any], output: Any, clean: Clean,
          seed: Mapping[str, str] | None = None, expects: Sequence[str] = ()) -> bool:
    """Whether one run passes, decided from `output`, the task's `seed` and the file patterns it `expects`
    the agent to write, by the grader the trial declares."""
    grader = trial.get("grader")
    if not isinstance(grader, Mapping) or not isinstance(output, Mapping):
        return False
    if grader.get("kind") == "check":
        if not output.get("files"):
            return False  # an agent that wrote nothing has not done the task, whatever the fixture says
        written = [str(name) for name in output["files"]]
        if not all(any(fnmatch(name, pattern) for name in written) for pattern in expects):
            return False  # the files that the task asks for are not among the ones written
        return _grade_check(root, str(trial.get("fixture")), {**(seed or {}), **(output.get("files") or {})}, clean)
    if grader.get("kind") == "key":
        return _grade_key(root, grader, output.get("answers"))
    return False


def _grade_check(root: Path, fixture: str, files: Any, clean: Clean) -> bool:
    """Write `files`, the seed and then the agent's, into a copy of the fixture and pass a copy that
    `ubiq check` reports no schema error for."""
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
    if not all(_transcript(run.get("transcript")) for run in runs):
        raise ValueError("needs a `transcript` for each run: the `sha256` and a positive `bytes` count of what "
                         "the agent command wrote")
    return data


def _transcript(value: Any) -> bool:
    return (isinstance(value, dict) and isinstance(value.get("sha256"), str)
            and re.fullmatch(r"[0-9a-f]{64}", value["sha256"]) is not None
            and isinstance(value.get("bytes"), int) and not isinstance(value["bytes"], bool) and value["bytes"] > 0)


def history_problem(root: Path, commit: str) -> str:
    """Why `commit` is not in the history of the checkout at `root`, or '' when it is or cannot be told.

    Nothing can be told for a directory that is not the top of a git repository with a commit, or
    for a shallow clone that lacks the commit, so no problem is reported there.
    """
    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)

    try:
        top = git("rev-parse", "--show-toplevel")
        if top.returncode != 0 or Path(top.stdout.strip()).resolve() != root.resolve() \
                or git("rev-parse", "--verify", "-q", "HEAD^{commit}").returncode != 0:
            return ""
        if git("cat-file", "-e", f"{commit}^{{commit}}").returncode != 0:
            return "" if git("rev-parse", "--is-shallow-repository").stdout.strip() == "true" else \
                "is not a commit of this repository"
        return "" if git("merge-base", "--is-ancestor", commit, "HEAD").returncode != 1 else \
            "is not an ancestor of the checked commit"
    except OSError:  # git is not installed
        return ""


def recorded(trial: Mapping[str, Any], result: Mapping[str, Any]) -> tuple[str | None, list[str]]:
    """(`passed`, `failed`, or None, problems) from the verdicts that `result` records for `trial`.

    A task passes when at least `pass` of its runs pass, and the trial passes when every task does.
    The outcome is None, with problems, when the result does not record each task `runs` times or
    records a task the trial does not have. Nothing is graded again here.
    """
    problems: list[str] = []
    wanted = trial.get("runs")
    passed = []
    known = {task.get("name") for task in trial.get("tasks", []) if isinstance(task, Mapping)}
    for name in sorted(known, key=str):
        runs = [r for r in result["runs"] if r["task"] == name]
        if len(runs) != wanted:
            problems.append(f"task {name} records {len(runs)} runs, but the trial makes {wanted}")
        else:
            passed.append(sum(r["verdict"] == "pass" for r in runs) >= trial.get("pass", 0))
    problems += [f"run {r['run']} names task {r['task']}, which the trial does not have"
                 for r in result["runs"] if r["task"] not in known]
    if problems:
        return None, problems
    return ("passed" if all(passed) else "failed"), []


def regraded(trial: Mapping[str, Any], result: Mapping[str, Any], root: Path, clean: Clean) -> list[str]:
    """The runs of `result` whose recorded verdict differs from grading their output again."""
    problems = []
    for run in result["runs"]:
        again = "pass" if grade(root, trial, run["output"], clean, task_seed(trial, run["task"]),
                     task_expects(trial, run["task"])) else "fail"
        if again != run["verdict"]:
            problems.append(f"run {run['run']} of task {run['task']} records verdict {run['verdict']}, "
                            f"but grading its output again gives {again}")
    return problems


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


@dataclass(frozen=True)
class State:
    """What the repository holds for one trial: its result, and why the result decides nothing."""

    name: str
    trial: RecordFile
    path: Path
    result: dict[str, Any] | None = None
    error: str = ""  # why the file is no result
    stale: tuple[str, ...] = ()  # the inputs that changed since the result
    named_by: tuple[RecordFile, str] | None = None  # the goal record and criterion that name the trial
    incomplete: bool = False  # an input of the trial is missing, so the result cannot be compared with it

    @property
    def fresh(self) -> bool:
        return self.result is not None and not self.stale and not self.incomplete


def _states(index: Index) -> list[State]:
    named = _named_by(index)
    found = []
    for name, trial in _trials(index).items():
        path = result_path(trial.path)
        by = named.get(name)
        if not path.is_file():
            found.append(State(name, trial, path, named_by=by))
            continue
        try:
            result = load(path)
        except ValueError as exc:
            found.append(State(name, trial, path, error=str(exc), named_by=by))
            continue
        if result["trial"] != name:
            found.append(State(name, trial, path, error=f"names trial {result['trial']}, but it sits beside "
                                                        f"trial {name}", named_by=by))
            continue
        problem = history_problem(index.config.root, result["commit"])
        if problem:
            found.append(State(name, trial, path, error=f"records commit {result['commit'][:12]}, which {problem}",
                               named_by=by))
            continue
        current = input_digests(index, trial)
        if current is None:  # a missing input is E006 or E022 on the trial itself
            found.append(State(name, trial, path, result, incomplete=True, named_by=by))
            continue
        found.append(State(name, trial, path, result, stale=tuple(stale_inputs(result["inputs"], current)),
                           named_by=by))
    return found


def diagnostics(index: Index, clean: Clean) -> list[Diagnostic]:
    """E023 and W029 for the trial results of `index`. A trial that no criterion names needs no
    result, but a result that exists is checked, and a fresh one is graded again with `clean`."""
    root = index.config.root
    found: list[Diagnostic] = []
    for state in _states(index):
        rel = state.path.relative_to(root).as_posix()
        if state.named_by and not state.path.is_file():
            goal, label = state.named_by
            found.append(Diagnostic("E023", f"criterion {label} of {goal.data.get('name')} names trial {state.name}, "
                                            f"which has no result ({rel}); run the trial and commit its result",
                                    goal.path, goal.line("criteria", label, "trial")))
        elif state.error:
            found.append(Diagnostic("E023", f"result of trial {state.name} {state.error}", state.path))
        elif state.incomplete:
            continue  # E006 or E022 names the missing input, and the result cannot be compared with it
        elif state.result is not None and state.stale:
            found.append(Diagnostic("W029", f"result of trial {state.name} is stale: {', '.join(state.stale)} changed "
                                            f"since commit {state.result['commit'][:12]}; run the trial again",
                                    state.path))
        elif state.result is not None:
            problems = recorded(state.trial.data, state.result)[1] + regraded(state.trial.data, state.result, root, clean)
            found += [Diagnostic("E023", f"result of trial {state.name}: {problem}", state.path) for problem in problems]
    return found


def outcomes(index: Index) -> dict[tuple[str, str], str]:
    """`(TRIALS, name)` -> `passed` or `failed` for each trial whose result is fresh and records every
    run, as the sync and `ubiq next` read it. A stale, missing, or unreadable result decides nothing.
    The recorded verdicts are used as they stand: `ubiq check` grades the outputs again."""
    decided = {}
    for state in _states(index):
        if state.result is not None and state.fresh:
            outcome, _ = recorded(state.trial.data, state.result)
            if outcome is not None:
                decided[(TRIALS, state.name)] = outcome
    return decided


def with_trials(results: Mapping[tuple[str, str], str] | None,
                index: Index) -> dict[tuple[str, str], str] | None:
    """`results` with the outcome of each fresh trial result added. Without `results` there is no
    run to read, so it stays None and a trial criterion is as undecided as a scenario one."""
    return None if results is None else {**results, **outcomes(index)}


def attention(index: Index) -> list[str]:
    """One line for each criterion whose trial has no result, an unreadable one, a stale one, or an input
    that is missing: the criteria that `ubiq next` reports as not met for want of the trial."""
    lines = []
    for state in _states(index):
        if state.named_by is None or (state.fresh and not state.error):
            continue
        goal, label = state.named_by
        if state.incomplete:
            lines.append(f"trial {state.name} has an input that is missing, so its result decides nothing and "
                         f"{goal.data.get('name')} {label} is not met")
            continue
        why = (state.error and f"its result {state.error}") or (
            f"its result is stale ({', '.join(state.stale)} changed)" if state.stale else "it has no result")
        lines.append(f"trial {state.name} needs a run: {why}, so {goal.data.get('name')} {label} is not met")
    return lines
