"""The version and check-wait steps of .github/workflows/release-version.yml.

    release_version.py version              choose the release version and write it to pyproject.toml
    release_version.py wait-for-checks SHA  wait until the checks that main requires pass on SHA

The workflow passes its inputs in the environment, so a rerun reads the same values as the first run.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import tomllib

STABLE = r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)"
RULESET = Path(".github/rulesets/main-required-checks.json")


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True)


def set_outputs(**values: str) -> None:
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        output.writelines(f"{name}={value}\n" for name, value in values.items())


def bump_rank(messages: list[str]) -> int:
    """0 for no release-worthy commit, else 1 for a fix, 2 for a feature, 3 for a breaking change."""
    rank = 0
    for message in messages:
        message = message.strip()
        header = re.match(r"([a-z]+)(?:\([^\n()]+\))?(!)?: .+", message, re.IGNORECASE)
        if not header:
            continue
        if header[2] or re.search(r"^BREAKING(?: CHANGE|-CHANGE): .+", message, re.MULTILINE):
            rank = 3
        elif header[1].lower() == "feat":
            rank = max(rank, 2)
        elif header[1].lower() == "fix":
            rank = max(rank, 1)
    return rank


def update_version() -> None:
    path = Path("pyproject.toml")
    # The dispatch SHA stays fixed on reruns, even after the version commit.
    base = os.environ["RELEASE_BASE_SHA"]
    current = tomllib.loads(git("show", base + ":pyproject.toml"))["project"]["version"]
    if not re.fullmatch(STABLE, current):
        raise SystemExit("The package version must be a stable version.")
    requested = os.environ.get("RELEASE_TAG", "")
    bump = os.environ["RELEASE_BUMP"]
    if requested:
        if not re.fullmatch("v?" + STABLE, requested):
            raise SystemExit("Expected a stable release version such as v1.2.3.")
        version = requested.removeprefix("v")
    else:
        if bump not in {"auto", "major", "minor", "patch"}:
            raise SystemExit("Expected auto, major, minor, or patch.")
        if bump == "auto":
            previous = "refs/tags/v" + current
            subprocess.run(["git", "merge-base", "--is-ancestor", previous, base], check=True)
            rank = bump_rank(git("log", "--format=%B%x00", previous + ".." + base).split("\0"))
            if not rank:
                print("No release-worthy commits since " + previous)
                set_outputs(release="false")
                raise SystemExit(0)
            bump = ("patch", "minor", "major")[rank - 1]
        parts = list(map(int, current.split(".")))
        index = ("major", "minor", "patch").index(bump)
        parts[index] += 1
        parts[index + 1:] = [0] * (2 - index)
        version = ".".join(map(str, parts))
    tag = "v" + version
    exists = subprocess.run(["git", "show-ref", "--verify", "--quiet", "refs/tags/" + tag], check=False)
    if exists.returncode not in (0, 1):
        raise SystemExit("Cannot inspect release tags.")
    if exists.returncode == 0:
        # A retry validates and publishes the original tag without moving it.
        commit = git("rev-parse", tag + "^{commit}").strip()
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", commit, "refs/remotes/origin/" + os.environ["DEFAULT_BRANCH"]],
            check=True,
        )
        if tomllib.loads(git("show", commit + ":pyproject.toml"))["project"]["version"] != version:
            raise SystemExit("Existing tag has a different package version. Refusing to move it.")
        subprocess.run(["git", "checkout", "--detach", commit], check=True)
    else:
        source = path.read_text()
        current = tomllib.loads(source)["project"]["version"]
        if tuple(map(int, version.split("."))) < tuple(map(int, current.split("."))):
            raise SystemExit("Release version must not decrease.")
        updated, count = re.subn(r'^version = "[^"]+"$', f'version = "{version}"', source, flags=re.MULTILINE)
        if count != 1 or tomllib.loads(updated)["project"]["version"] != version:
            raise SystemExit("Expected exactly one project version field.")
        path.write_text(updated)
    set_outputs(release="true", tag=tag, existing="true" if exists.returncode == 0 else "false")


def wait_for_checks(commit: str) -> None:
    ruleset = json.loads(RULESET.read_text())
    required = [
        (check["context"], check.get("integration_id"))
        for rule in ruleset["rules"] if rule["type"] == "required_status_checks"
        for check in rule["parameters"]["required_status_checks"]
    ]
    if not required:
        raise SystemExit("No required checks are recorded for main.")
    passing = {"success", "skipped", "neutral"}
    deadline = time.monotonic() + 60 * int(os.environ.get("RELEASE_CHECK_MINUTES", "45"))
    while True:
        listing = subprocess.run(
            ["gh", "api", f"repos/{os.environ['GH_REPO']}/commits/{commit}/check-runs?per_page=100"],
            check=True, capture_output=True, text=True,
        ).stdout
        runs = json.loads(listing)["check_runs"]

        def latest(context, app, runs=runs):
            matches = [run for run in runs
                       if run["name"] == context and (app is None or run["app"]["id"] == app)]
            return max(matches, key=lambda run: run["id"], default=None)

        state = {context: latest(context, app) for context, app in required}
        failed = [f"{name} ({run['conclusion']})" for name, run in state.items()
                  if run and run["status"] == "completed" and run["conclusion"] not in passing]
        if failed:
            raise SystemExit("Required checks failed on the release commit: " + ", ".join(failed))
        pending = [name for name, run in state.items() if not run or run["status"] != "completed"]
        if not pending:
            print(f"All {len(state)} required checks passed on {commit[:12]}.", flush=True)
            return
        if time.monotonic() > deadline:
            raise SystemExit("Timed out waiting for required checks: " + ", ".join(pending))
        print("Waiting for: " + ", ".join(pending), flush=True)
        time.sleep(int(os.environ.get("RELEASE_POLL_SECONDS", "20")))


def main(argv: list[str]) -> int:
    if argv == ["version"]:
        update_version()
    elif len(argv) == 2 and argv[0] == "wait-for-checks":
        wait_for_checks(argv[1])
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
