#!/usr/bin/env python3
"""Tell whether a queued run of the github-sync `apply` job makes the running one redundant.

Every apply run syncs every record on `main` and reads GitHub as it is when the run starts, so a
burst of pull request events needs one sync, the last. A pull request run that finds a newer run
of the workflow still waiting for its own `apply` job has nothing left to do. A push to `main`,
a manual dispatch and a run with nothing newer waiting always run.

Usage: sync_queue.py
Prints `superseded=true` or `superseded=false` for GITHUB_OUTPUT. Needs GH_TOKEN, GH_REPO,
GITHUB_RUN_ID and GITHUB_EVENT_NAME; WORKFLOW names the workflow file (default github-sync.yml). Any failure to read GitHub prints `superseded=false`: the run then syncs.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys

WAITING = ("queued", "pending", "waiting")
APPLYING_EVENTS = ("pull_request", "push", "workflow_dispatch")


def will_apply(jobs: list[dict]) -> bool:
    """True when a run's `apply` job is still to run (it exists, is waiting, and has no result)."""
    return any(job["name"] == "apply" and job["status"] in WAITING and not job.get("conclusion") for job in jobs)


def superseded(event: str, run_id: int, waiting_runs: list[dict], jobs_of) -> bool:
    """True for a pull request run when a newer waiting run will run `apply`.

    `waiting_runs` are workflow runs as the API lists them; `jobs_of(run_id)` returns a run's jobs.
    """
    if event != "pull_request":
        return False
    return any(run["id"] > run_id and run["event"] in APPLYING_EVENTS and will_apply(jobs_of(run["id"]))
               for run in waiting_runs)


def gh(path: str) -> dict:
    out = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def main() -> int:
    repo, workflow = os.environ["GH_REPO"], os.environ.get("WORKFLOW", "github-sync.yml")
    try:
        runs: list[dict] = []
        for status in WAITING:
            runs += gh(f"repos/{repo}/actions/workflows/{workflow}/runs?status={status}&per_page=100")["workflow_runs"]
        result = superseded(os.environ["GITHUB_EVENT_NAME"], int(os.environ["GITHUB_RUN_ID"]), runs,
                            lambda rid: gh(f"repos/{repo}/actions/runs/{rid}/jobs?per_page=100")["jobs"])
    except (subprocess.CalledProcessError, OSError, ValueError, KeyError) as error:
        print(f"could not read the queue: {error}", file=sys.stderr)
        result = False
    print(f"superseded={'true' if result else 'false'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
