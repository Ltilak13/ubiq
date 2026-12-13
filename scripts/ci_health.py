#!/usr/bin/env python3
"""Read the Actions and releases APIs, write CI health numbers to the job summary, fail past a limit.

The numbers: the failure rate of the last 100 completed `ci` runs, the 90th percentile run time of
`ci` and of `github-sync` in minutes, the `github-sync` runs waiting, and the commits and days
since the latest release. A run that was cancelled counts as a failure unless a newer push
superseded a pull request run. The limits come from the environment of the workflow that runs this
script ([ci-health.yml](../.github/workflows/ci-health.yml)), so the workflow states them. The failed run is the
flag: nothing here writes an issue.

Usage: ci_health.py
Needs GH_TOKEN and GH_REPO. Limits: MAX_FAILURE_RATE, MAX_CI_P90_MINUTES, MAX_SYNC_P90_MINUTES,
MAX_WAITING_RUNS, MAX_COMMITS_SINCE_RELEASE, MAX_DAYS_SINCE_RELEASE. Writes the summary to
GITHUB_STEP_SUMMARY when it is set, else to standard output.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from datetime import datetime, timezone

BAD = ("failure", "timed_out", "cancelled")
WAITING = ("queued", "pending", "waiting")


def parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def failure_rate(runs: list[dict]) -> float:
    """Share of completed runs that failed, timed out or were cancelled (a cancelled pull request run is not a failure)."""
    done = [run for run in runs if run.get("conclusion")]
    bad = [run for run in done if run["conclusion"] in ("failure", "timed_out")
           or (run["conclusion"] == "cancelled" and run["event"] != "pull_request")]
    return len(bad) / len(done) if done else 0.0


def p90_minutes(runs: list[dict]) -> float:
    """90th percentile (nearest rank) of the minutes from start to last update of the completed runs."""
    spans = sorted((parse_time(run["updated_at"]) - parse_time(run["run_started_at"])).total_seconds() / 60
                   for run in runs if run.get("conclusion") and run.get("run_started_at"))
    return spans[max(math.ceil(0.9 * len(spans)) - 1, 0)] if spans else 0.0


def evaluate(metrics: dict[str, float], limits: dict[str, float]) -> list[str]:
    """The names of the metrics that pass their limit."""
    return [name for name, value in metrics.items() if value > limits[name]]


def summary(metrics: dict[str, float], limits: dict[str, float]) -> str:
    rows = [f"| {name} | {value:.2f} | {limits[name]:g} | {'over' if value > limits[name] else 'ok'} |"
            for name, value in metrics.items()]
    return "\n".join(["## CI health", "", "| Metric | Value | Limit | |", "| --- | --- | --- | --- |", *rows, ""])


def gh(path: str) -> dict:
    out = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def collect(repo: str, now: datetime) -> dict[str, float]:
    base = f"repos/{repo}/actions/workflows"
    ci = gh(f"{base}/ci.yml/runs?status=completed&per_page=100")["workflow_runs"]
    sync = gh(f"{base}/github-sync.yml/runs?status=completed&per_page=100")["workflow_runs"]
    waiting = sum(gh(f"{base}/github-sync.yml/runs?status={status}&per_page=1")["total_count"] for status in WAITING)
    release = gh(f"repos/{repo}/releases/latest")
    ahead = gh(f"repos/{repo}/compare/{release['tag_name']}...main?per_page=1")["ahead_by"]
    return {
        "MAX_FAILURE_RATE": failure_rate(ci),
        "MAX_CI_P90_MINUTES": p90_minutes(ci),
        "MAX_SYNC_P90_MINUTES": p90_minutes(sync),
        "MAX_WAITING_RUNS": float(waiting),
        "MAX_COMMITS_SINCE_RELEASE": float(ahead),
        "MAX_DAYS_SINCE_RELEASE": (now - parse_time(release["published_at"])).total_seconds() / 86400,
    }


def main() -> int:
    limits = {name: float(os.environ[name]) for name in (
        "MAX_FAILURE_RATE", "MAX_CI_P90_MINUTES", "MAX_SYNC_P90_MINUTES", "MAX_WAITING_RUNS",
        "MAX_COMMITS_SINCE_RELEASE", "MAX_DAYS_SINCE_RELEASE")}
    metrics = collect(os.environ["GH_REPO"], datetime.now(timezone.utc))
    text = summary(metrics, limits)
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(text)
    else:
        print(text)
    over = evaluate(metrics, limits)
    if over:
        print(f"over the limit: {', '.join(over)}", file=sys.stderr)
    return 1 if over else 0


if __name__ == "__main__":
    sys.exit(main())
