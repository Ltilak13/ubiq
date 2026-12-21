"""Run a trial outside CI and write its result (decision 0023).

    run_trial.py NAME --agent COMMAND [--model MODEL] [--ubiq SPEC | --no-install]

The runner reads the trial record `NAME` in this checkout. For each run of each task it copies the
fixture to a fresh directory outside the checkout, with no git history, and runs the agent command
there. The operator names the agent: any command that reads the prompt on standard input, works in
its current directory, and exits. The ubiq package never starts an agent or calls a model.

The command runs with these variables:

    UBIQ_TRIAL_PROMPT    a file with the persona, the skill, and the task
    UBIQ_TRIAL_PERSONA   a file with the persona record
    UBIQ_TRIAL_SKILL     a copy of the skill's directory
    UBIQ_TRIAL_DOCS      a copy of the docs the persona may read
    UBIQ_TRIAL_TASK      a file with the task
    UBIQ_TRIAL_COMMANDS  the commands the persona may run, one per line

and `ubiq` on `PATH`, installed once into a virtual environment outside the checkout from `--ubiq`
(default: this checkout). The runner offers the persona's limits; confining the agent to them is the
agent command's job. A `check` run's output is every file the agent added or changed in its copy of
the fixture. A `key` run's output is the `answers.json` that the agent writes there.

Each run records a transcript: the digest and size of what the agent command wrote to its standard
output and error. A command that writes nothing makes the runner stop with exit status 2, because
`ubiq check` would not accept a run without one.

The result goes to `NAME.result.json` beside the record. The exit status is 0 when the trial passes,
1 when it fails, and 2 when it could not run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from ubiq.build import schema_clean
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.schemas import RecordFile
from ubiq.trial_results import (
    SKIPPED_DIRECTORIES,
    VERSION,
    grade,
    input_digests,
    recorded,
    result_path,
    task_expects,
    task_seed,
)
from ubiq.trials import namespace_files

ANSWERS = "answers.json"
ENVIRONMENT = ".ubiq-trial"  # the run's own files, kept out of its output


class TrialError(Exception):
    """The trial cannot run: a record is missing or the agent could not start."""


def find(index: Index, namespace: str, name: str) -> RecordFile:
    for file in namespace_files(index, namespace):
        if file.data.get("name") == name:
            return file
    raise TrialError(f"no {namespace} record named {name}")


def snapshot(directory: Path) -> dict[str, str]:
    """Each file of `directory` by relative path, with its content digest."""
    return {path.relative_to(directory).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(directory.rglob("*"))
            if path.is_file() and ENVIRONMENT not in path.relative_to(directory).parts}


def changed_files(directory: Path, before: Mapping[str, str]) -> dict[str, str]:
    """The text of each file that the agent added or changed since `before`."""
    now = snapshot(directory)
    files = {}
    for name, digest in now.items():
        if before.get(name) != digest:
            try:
                files[name] = (directory / name).read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
    return files


def read_output(grader: Mapping[str, Any], directory: Path, before: Mapping[str, str]) -> dict[str, Any]:
    if grader.get("kind") == "key":
        try:
            answers = json.loads((directory / ANSWERS).read_text(encoding="utf-8"))["answers"]
        except (OSError, ValueError, KeyError, TypeError):
            answers = {}
        return {"answers": answers if isinstance(answers, dict) else {}}
    return {"files": changed_files(directory, before)}


def prepare(run_dir: Path, root: Path, trial: RecordFile, persona: RecordFile, skill: RecordFile,
            task: Mapping[str, Any]) -> dict[str, str]:
    """Copy the fixture into `run_dir` and write what the agent is given beside it; return the variables."""
    shutil.copytree(root / str(trial.data["fixture"]), run_dir,
                    ignore=shutil.ignore_patterns(*SKIPPED_DIRECTORIES))
    for name, text in task_seed(trial.data, task["name"]).items():
        (run_dir / name).parent.mkdir(parents=True, exist_ok=True)
        (run_dir / name).write_text(text, encoding="utf-8")
    given = run_dir / ENVIRONMENT
    docs = given / "docs"
    for pattern in persona.data.get("reads", []):
        for path in root.glob(pattern):
            if path.is_file():
                target = docs / path.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
    skill_copy = given / "skill"
    shutil.copytree(skill.path.parent, skill_copy, ignore=shutil.ignore_patterns(*SKIPPED_DIRECTORIES))
    prompt = (f"{persona.text.strip()}\n\n---\n\n{skill.text.strip()}\n\n---\n\nYour task:\n\n"
              f"{str(task['prompt']).strip()}\n")
    files = {"persona.md": persona.text, "task.md": str(task["prompt"]) + "\n", "prompt.md": prompt,
             "commands.txt": "\n".join(str(c) for c in persona.data.get("commands", [])) + "\n"}
    for name, text in files.items():
        (given / name).write_text(text, encoding="utf-8")
    return {"UBIQ_TRIAL_PROMPT": str(given / "prompt.md"), "UBIQ_TRIAL_PERSONA": str(given / "persona.md"),
            "UBIQ_TRIAL_SKILL": str(skill_copy), "UBIQ_TRIAL_DOCS": str(docs),
            "UBIQ_TRIAL_TASK": str(given / "task.md"), "UBIQ_TRIAL_COMMANDS": str(given / "commands.txt")}


def install_ubiq(base: Path, spec: str) -> Path:
    """A virtual environment under `base` with ubiq installed from `spec`; its `bin` directory."""
    venv = base / "venv"
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    subprocess.run([str(venv / "bin" / "python"), "-m", "pip", "install", "-q", spec], check=True)
    return venv / "bin"


def run_agent(command: str, run_dir: Path, variables: Mapping[str, str], bin_dir: Path | None,
              timeout: int) -> dict[str, Any]:
    """Run the agent command and return the transcript it left: the SHA-256 and the size of what it wrote to
    its standard output and error, which is shown on this process's standard error as it ends."""
    env = {**os.environ, **variables}
    if bin_dir is not None:
        env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    prompt = Path(variables["UBIQ_TRIAL_PROMPT"]).read_bytes()
    written = b""
    try:
        done = subprocess.run(shlex.split(command), cwd=run_dir, env=env, input=prompt, timeout=timeout,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        written = done.stdout
    except subprocess.TimeoutExpired as exc:
        written = exc.stdout or b""
        print(f"agent did not finish: {exc}", file=sys.stderr)  # the run is graded on what it left
    except OSError as exc:
        print(f"agent did not finish: {exc}", file=sys.stderr)
    sys.stderr.write(written.decode("utf-8", errors="replace"))
    return {"sha256": hashlib.sha256(written).hexdigest(), "bytes": len(written)}


def head(root: Path) -> str:
    out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=False)
    sha = out.stdout.strip()
    if out.returncode != 0 or len(sha) != 40:
        raise TrialError("the checkout has no commit to record")
    if subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True,
                      check=False).stdout.strip():
        print("warning: the checkout has uncommitted changes; the result names the commit it started from",
              file=sys.stderr)
    return sha


def run_trial(root: Path, name: str, agent: str, model: str, *, ubiq: str | None, timeout: int = 1800,
              scratch: Path | None = None) -> tuple[Path, str]:
    """Run trial `name` and write its result. Returns the result path and `passed` or `failed`."""
    root = root.resolve()
    index = Index(load_config(root))
    trial = find(index, "trial", name)
    persona = find(index, "persona", str(trial.data["persona"]))
    skill = find(index, "skill", str(trial.data["skill"]))
    inputs = input_digests(index, trial)
    if inputs is None:
        raise TrialError(f"trial {name} has a missing input; run `ubiq check`")
    commit = head(root)
    if scratch is not None:
        scratch = scratch.resolve()
        if scratch.is_relative_to(root):
            raise TrialError("the scratch directory must be outside the checkout")
        scratch.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="ubiq-trial-", dir=scratch)).resolve()
    if base.is_relative_to(root):
        raise TrialError("the scratch directory must be outside the checkout")
    bin_dir = install_ubiq(base, ubiq or str(root)) if ubiq != "" else None
    records = []
    for task in trial.data["tasks"]:
        for number in range(1, trial.data["runs"] + 1):
            run_dir = base / f"{task['name']}-{number}"
            variables = prepare(run_dir, root, trial, persona, skill, task)
            before = snapshot(run_dir)
            transcript = run_agent(agent, run_dir, variables, bin_dir, timeout)
            if not transcript["bytes"]:
                raise TrialError(f"the agent command wrote nothing for {task['name']} run {number}, so the run has "
                                 "no transcript to record; use an agent command that prints its transcript")
            output = read_output(trial.data["grader"], run_dir, before)
            verdict = "pass" if grade(root, trial.data, output, schema_clean, task_seed(trial.data, task["name"]),
                                    task_expects(trial.data, task["name"])) else "fail"
            records.append({"task": task["name"], "run": number, "output": output, "verdict": verdict,
                            "transcript": transcript})
            print(f"{task['name']} run {number}: {verdict}", file=sys.stderr)
    result = {"version": VERSION, "trial": name, "commit": commit, "agent": {"command": agent, "model": model},
              "inputs": inputs, "runs": records}
    path = result_path(trial.path)
    path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    outcome, _ = recorded(trial.data, result)
    return path, outcome or "failed"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a trial outside CI and write its result.")
    parser.add_argument("trial", help="the name of the trial record")
    parser.add_argument("--agent", required=True, help="the command that runs the agent")
    parser.add_argument("--model", default="unknown", help="the model the agent command uses, as recorded")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="the checkout (default: the current directory)")
    parser.add_argument("--ubiq", help="what to pip install into the run environment (default: the checkout)")
    parser.add_argument("--no-install", action="store_true", help="run with the ubiq already on PATH")
    parser.add_argument("--timeout", type=int, default=1800, help="seconds each run may take")
    parser.add_argument("--scratch", type=Path, help="a directory outside the checkout; each invocation makes a fresh directory in it")
    args = parser.parse_args(argv)
    try:
        path, outcome = run_trial(args.root, args.trial, args.agent, args.model,
                                  ubiq="" if args.no_install else args.ubiq, timeout=args.timeout,
                                  scratch=args.scratch)
    except (TrialError, subprocess.CalledProcessError, KeyError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"{outcome}: {path}")
    return 0 if outcome == "passed" else 1


if __name__ == "__main__":
    sys.exit(main())
