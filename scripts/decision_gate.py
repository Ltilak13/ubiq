#!/usr/bin/env python3
"""Hold a pull request that is stacked above a decision the owner has not yet accepted by merging.

A decision record with `status: proposed` and `accept_on_merge: true` is accepted when the owner
merges the pull request that proposes it (docs/decisions/0025-decision-first-stack.md). Until that
merge, the work stacked on it must not land. This gate fails:

- a pull request whose base branch carries such a decision that the trunk does not carry yet: it is
  stacked above an unaccepted decision;
- a decision's own pull request when another pull request merged into its branch, and that pull
  request's head is still in its history: the merged work would land as part of the decision.

A decision's own pull request passes while it is proposed. The gate reads git, so a layer stays held
while its base carries the proposal, even when the decision's pull request was closed.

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

DECISIONS = "docs/decisions"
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


def problems(head: dict[str, dict], base: dict[str, dict], trunk: dict[str, dict],
             folded: Iterable[int] = ()) -> list[str]:
    """Why the pull request must not merge; empty when it may."""
    below = pending(base, trunk)
    found = [f"{path} is proposed and not merged: this pull request is stacked above it. "
             "The owner accepts the decision by merging its pull request; then run this check again."
             for path in sorted(below)]
    own = pending(head, trunk) - below
    found += [f"pull request #{number} merged into this decision's branch, so its work would land as part "
              f"of {', '.join(sorted(own))}. Remove its commits from the branch."
              for number in folded if own]
    return found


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


def main() -> int:
    repo = Path.cwd()
    trunk_ref, base_ref = f"origin/{os.environ['TRUNK']}", f"origin/{os.environ['BASE_REF']}"
    head_sha = os.environ["HEAD_SHA"]
    trunk, base, head = (records_at(repo, rev) for rev in (trunk_ref, base_ref, head_sha))
    folded: list[int] = []
    if pending(head, trunk) - pending(base, trunk):
        merged = merged_into(os.environ["GH_REPO"], os.environ["HEAD_REF"])
        folded = folded_pulls(merged, lambda sha: is_ancestor(repo, sha, head_sha))
    found = problems(head, base, trunk, folded)
    for line in found:
        print(f"::error title=Decision gate::{line}")
    if not found:
        print("No unaccepted decision below this pull request.")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
