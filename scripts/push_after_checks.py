#!/usr/bin/env python3
"""Commit the working tree's changes to the named files and push the commit to the default branch
once main's required checks pass on it.

main accepts a commit only after its required checks pass on that exact commit
(.github/rulesets/main-required-checks.json), and a push made with a workflow's token starts no
workflow. So this pushes the commit to a temporary branch, dispatches each workflow that reports a
required check there, waits for the checks, and then pushes the commit to the default branch. If the
default branch moved meanwhile, the push is refused and nothing changes: the next run starts again.

Usage: push_after_checks.py --message MSG --branch NAME FILE...
Needs GH_TOKEN, GH_REPO and DEFAULT_BRANCH, and a checkout of the default branch.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

WORKFLOWS = ("ci.yml", "no-code-checks.yml", "inventory-example.yml", "pr-title.yml", "decision-gate.yml")
PASSING = {"success", "skipped", "neutral"}
RULESET = Path(".github/rulesets/main-required-checks.json")


def git(*args: str) -> str:
    """Run git with the gh credential helper, so the workflow token pushes."""
    command = ["git", "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential", *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def required_checks() -> list[tuple[str, int | None]]:
    ruleset = json.loads(RULESET.read_text())
    return [(check["context"], check.get("integration_id"))
            for rule in ruleset["rules"] if rule["type"] == "required_status_checks"
            for check in rule["parameters"]["required_status_checks"]]


def latest(runs: list[dict], context: str, app: int | None) -> dict | None:
    """The newest check run named `context`, from app `app` when one is given."""
    matches = [run for run in runs if run["name"] == context and (app is None or run["app"]["id"] == app)]
    return max(matches, key=lambda run: run["id"], default=None)


def wait_for_checks(commit: str, required: list[tuple[str, int | None]], minutes: int, poll: int,
                    failure: str = "Required checks failed") -> None:
    """Wait until each required check passes on `commit`; exit with `failure` when one fails."""
    deadline = time.monotonic() + 60 * minutes
    while True:
        listing = subprocess.run(["gh", "api", f"repos/{os.environ['GH_REPO']}/commits/{commit}/check-runs?per_page=100"],
                                 check=True, capture_output=True, text=True).stdout
        runs = json.loads(listing)["check_runs"]

        state = {context: latest(runs, context, app) for context, app in required}
        failed = [f"{name} ({run['conclusion']})" for name, run in state.items()
                  if run and run["status"] == "completed" and run["conclusion"] not in PASSING]
        if failed:
            raise SystemExit(f"{failure}: " + ", ".join(failed))
        pending = [name for name, run in state.items() if not run or run["status"] != "completed"]
        if not pending:
            print(f"All {len(state)} required checks passed on {commit[:12]}.", flush=True)
            return
        if time.monotonic() > deadline:
            raise SystemExit("Timed out waiting for required checks: " + ", ".join(pending))
        print("Waiting for: " + ", ".join(pending), flush=True)
        time.sleep(poll)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--message", required=True)
    parser.add_argument("--branch", required=True, help="the temporary branch the checks run on")
    parser.add_argument("files", nargs="+")
    args = parser.parse_args(argv)
    default = os.environ["DEFAULT_BRANCH"]
    if not git("status", "--porcelain", "--", *args.files):
        print("Nothing to commit.")
        return 0
    required = required_checks()
    if not required:
        raise SystemExit("No required checks are recorded for main.")
    base = git("rev-parse", "HEAD")
    git("-c", "user.name=github-actions[bot]", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
        "commit", "-m", args.message, "--", *args.files)
    commit = git("rev-parse", "HEAD")
    git("fetch", "--quiet", "origin", default)
    if git("rev-parse", "FETCH_HEAD") != base:
        print(f"{default} advanced past {base[:12]}; the next run records the steps again.", file=sys.stderr)
        return 0
    git("push", "--force", "origin", f"HEAD:refs/heads/{args.branch}")
    try:
        for workflow in WORKFLOWS:
            subprocess.run(["gh", "workflow", "run", workflow, "--ref", args.branch], check=True)
        wait_for_checks(commit, required, int(os.environ.get("CHECK_MINUTES", "45")),
                        int(os.environ.get("CHECK_POLL_SECONDS", "20")))
        try:
            git("push", "origin", f"HEAD:refs/heads/{default}")
        except subprocess.CalledProcessError as exc:
            print(f"{default} refused the commit (it moved meanwhile?): {exc.stderr}", file=sys.stderr)
            return 0
        print(f"Pushed {commit[:12]} to {default}.")
    finally:
        subprocess.run(["git", "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential",
                        "push", "--quiet", "origin", "--delete", args.branch], check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
