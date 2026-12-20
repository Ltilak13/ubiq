#!/usr/bin/env python3
"""Mark a pull request that is stacked above a decision the owner has not yet accepted by merging.

A decision record with `status: proposed` and `accept_on_merge: true` is accepted when the owner
merges the pull request that proposes it (docs/decisions/0025-decision-first-stack.md). That pull
request is the proposal, and the stack above it is a prototype of the decision: no layer is accepted
on its own. The gate tells the reader which layers those are. It is not a required check, because the
owner merges a whole stack in one action while the top's gate would still be failing. It reports:

- a notice, with a passing check, for a pull request whose base branch carries such a decision that
  the trunk does not carry yet: it is a prototype of that decision, not accepted. The notice names
  the decision and its pull request, which the plan step that tracks the decision records, as a
  `::notice` annotation, a log line, and a job summary line;
- an error, with a failing check, for a decision's own pull request when another pull request merged
  into its branch and that pull request's head is still in its history: the merged work would land as
  part of the decision.

Any other failure also fails the check: records the gate cannot read, a malformed decision, an API
failure. A decision's own pull request passes while it is proposed. The gate reads git, so a layer is
marked while its base carries the proposal, even when the decision's pull request was closed.

Nothing mechanical stops a prototype layer from being retargeted to the trunk and merged alone. That
is accepted while the owner is the only one who merges.

The gate stays a failing check: a neutral or skipped check would pass a ruleset. It writes the same
lines to the job summary.

Usage: decision_gate.py
Reads BASE_REF, HEAD_REF, HEAD_SHA and TRUNK, and GH_TOKEN and GH_REPO for the merged pull requests.
Needs a checkout with the base branch and the trunk fetched (`origin/<branch>`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterable
from pathlib import Path

import yaml
from decision_pull import proposal_pull

DECISIONS = "docs/decisions"
PLANS = "docs/plans"
RECORD = re.compile(r"^[0-9]+-.*\.md$")


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout


def frontmatter(text: str) -> dict:
    if not text.startswith("---\n"):
        return {}
    end = text.find("\n---", 4)
    data = yaml.safe_load(text[4:end]) if end != -1 else None
    return data if isinstance(data, dict) else {}


def records_at(repo: Path, rev: str) -> dict[str, dict]:
    """Each decision record at a revision, by path."""
    names = git(repo, "ls-tree", "--name-only", f"{rev}:{DECISIONS}").split()
    return {f"{DECISIONS}/{name}": frontmatter(git(repo, "show", f"{rev}:{DECISIONS}/{name}"))
            for name in names if RECORD.match(name)}


def merge_accepts(record: dict) -> bool:
    return record.get("status") == "proposed" and record.get("accept_on_merge") is True


def pending(records: dict[str, dict], trunk: dict[str, dict]) -> set[str]:
    """The merge-accept decisions in `records` whose proposal has not reached the trunk."""
    return {path for path, record in records.items()
            if merge_accepts(record) and trunk.get(path, {}).get("accept_on_merge") is not True}


def title(path: str, record: dict) -> str:
    """The notice's title: the layer is a prototype of the decision, not accepted."""
    return f"Prototype of decision {record.get('name') or path}, not accepted"


def prototypes(base: dict[str, dict], trunk: dict[str, dict], pulls: dict[str, int] | None = None) -> list[str]:
    """One notice for each unaccepted decision below the pull request. `pulls` maps a decision to its pull request."""
    found = []
    for path in sorted(pending(base, trunk)):
        number = (pulls or {}).get(path)
        where = f"pull request #{number}" if number else "its pull request"
        named = f" (PR #{number})" if number else ""
        found.append(f"{title(path, base[path])}{named}: this pull request is stacked above {where}, which proposes "
                     f"{path}. No layer is accepted on its own: the owner accepts the decision, and this prototype "
                     f"with it, only by merging {where}. This check passes and is not required. It runs again when "
                     f"this pull request's base changes.")
    return found


def problems(head: dict[str, dict], base: dict[str, dict], trunk: dict[str, dict],
             folded: Iterable[int] = ()) -> list[str]:
    """Why the pull request must not merge; empty when it may."""
    own = pending(head, trunk) - pending(base, trunk)
    return [f"pull request #{number} merged into this decision's branch, so its work would land as part "
            f"of {', '.join(sorted(own))}. Remove its commits from the branch."
            for number in folded if own]


def folded_pulls(merged: Iterable[dict], contains: Callable[[str], bool]) -> list[int]:
    """The merged pull requests whose head is still in the decision branch's history."""
    return sorted(pull["number"] for pull in merged if pull.get("merged_at") and contains(pull["head"]["sha"]))


def merged_into(repo_slug: str, branch: str) -> list[dict]:
    """The closed pull requests whose base is `branch`, one JSON object per line from `gh api`."""
    command = ["gh", "api", "--paginate", f"repos/{repo_slug}/pulls?state=closed&base={branch}&per_page=100",
               "--jq", ".[] | {number, merged_at, head: {sha: .head.sha}}"]
    out = subprocess.run(command, check=True, capture_output=True, text=True).stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def is_ancestor(repo: Path, sha: str, head: str) -> bool:
    command = ["git", "-C", str(repo), "merge-base", "--is-ancestor", sha, head]
    return subprocess.run(command, capture_output=True, check=False).returncode == 0


def plans_at(repo: Path, rev: str) -> dict[str, dict]:
    """Each plan's frontmatter at a revision, by name."""
    paths = git(repo, "ls-tree", "--name-only", "-r", rev, f"{PLANS}/").split()
    return {Path(path).stem: frontmatter(git(repo, "show", f"{rev}:{path}")) for path in paths if path.endswith(".md")}


def run(repo: Path) -> tuple[list[str], list[str]]:
    """The prototype notices and the errors for the pull request in the environment."""
    trunk_ref, base_ref = f"origin/{os.environ['TRUNK']}", f"origin/{os.environ['BASE_REF']}"
    head_sha = os.environ["HEAD_SHA"]
    trunk, base, head = (records_at(repo, rev) for rev in (trunk_ref, base_ref, head_sha))
    folded: list[int] = []
    if pending(head, trunk) - pending(base, trunk):
        merged = merged_into(os.environ["GH_REPO"], os.environ["HEAD_REF"])
        folded = folded_pulls(merged, lambda sha: is_ancestor(repo, sha, head_sha))
    plans = plans_at(repo, base_ref)
    pulls = {path: number for path in pending(base, trunk)
             if (number := proposal_pull(base[path], plans)) is not None}
    return prototypes(base, trunk, pulls), problems(head, base, trunk, folded)


def main() -> int:
    try:
        notices, errors = run(Path.cwd())
    except (KeyError, subprocess.CalledProcessError, ValueError, yaml.YAMLError, OSError) as error:
        detail = (error.stderr or "").strip() if isinstance(error, subprocess.CalledProcessError) else ""
        notices, errors = [], [f"the gate could not read the records: {type(error).__name__}: {error} {detail}".strip()]
    for line in notices:
        heading, _, _ = line.partition(": ")
        print(f"::notice title={heading.split(' (PR')[0]}::{line}")
        print(line)
    for line in errors:
        print(f"::error title=Decision gate::{line}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as out:
            out.write("".join(f"- {line}\n" for line in [*notices, *errors])
                      or "No unaccepted decision below this pull request.\n")
    if not (notices or errors):
        print("No unaccepted decision below this pull request.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
