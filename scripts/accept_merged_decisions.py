#!/usr/bin/env python3
"""Record on the default branch that the owner accepted a decision by merging its pull request.

A decision record with `status: proposed` and `accept_on_merge: true` is accepted when the owner
merges the pull request that proposes it (docs/decisions/0025-decision-first-stack.md). Once that
record is on the default branch, its pull request has merged. For each such record this finds the
commit that added `accept_on_merge: true`, the pull request that brought that commit to the default
branch, and who merged it. If the repository owner merged it, it writes:

- on the decision: `status: accepted`, `decided` (the merge date), and `by`
  ("OWNER accepted it by merging pull request N");
- on each plan step whose `pr` names that pull request and that cites no tests or scenarios:
  `status: done` and a `review` that says the same.

When the owner merges a whole stack in one action, GitHub merges the top into the default branch once
and marks every layer merged, so the pull request that brought the commit can be the bottom of the
stack, below the decision. It can also be a layer that keeps its stack branch as its base: its merge
commit in the history of the default branch shows that it merged there. The decision's pull request is the `pr` of the plan step that tracks the
decision (scripts/decision_pull.py), the lookup that the decision gate shares. A decision that names
no such step falls back to the lowest layer of that stack whose head holds the commit that opted it in.

A merge by anyone else accepts nothing: the record stays proposed and the output says why. It edits
only files in the checkout and prints what it did as JSON; the workflow commits the change.

Usage: accept_merged_decisions.py
Reads GH_REPO and DEFAULT_BRANCH, and OWNER (default: the owner in GH_REPO). Calls `gh api`.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import yaml
from decision_pull import proposal_pull

DECISIONS = "docs/decisions"
PLANS = "docs/plans"
FIELD = "accept_on_merge: true"
UNTESTABLE = ("A decision is the owner's judgment, and the owner's merge of its pull request is the "
              "acceptance; no test can decide it.")


def frontmatter(text: str) -> tuple[dict, int]:
    """The frontmatter and the index of its closing `---` line, or ({}, -1)."""
    lines = text.split("\n")
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return {}, -1
    end = lines.index("---", 1)
    data = yaml.safe_load("\n".join(lines[1:end]))
    return (data if isinstance(data, dict) else {}), end


def pending(root: Path) -> list[Path]:
    """The decision records on this branch that merging accepted, still marked proposed."""
    found = []
    for path in sorted((root / DECISIONS).glob("[0-9]*.md")):
        record, _ = frontmatter(path.read_text())
        if record.get("status") == "proposed" and record.get("accept_on_merge") is True:
            found.append(path)
    return found


def opt_in_commit(root: Path, path: Path) -> str:
    """The first commit that added `accept_on_merge: true` to the record."""
    out = subprocess.run(["git", "-C", str(root), "log", "--reverse", "--format=%H", "-G", f"^{FIELD}$", "--",
                          str(path.relative_to(root))], check=True, capture_output=True, text=True).stdout
    return out.split()[0] if out.split() else ""


def merging_pull(pulls: list[dict], trunk: str, on_trunk: Callable[[str], bool]) -> dict | None:
    """The pull request that brought a commit to the trunk: the earliest one merged into it.

    A layer of a stack merged in one action keeps its stack branch as its base, so its base does not name
    the trunk. Its merge commit is in the trunk's history, and that also shows that it merged into the trunk."""
    merged = [p for p in pulls if p.get("merged_at")
              and (p["base"]["ref"] == trunk or on_trunk(p.get("merge_commit_sha") or ""))]
    return min(merged, key=lambda p: p["merged_at"]) if merged else None


def in_history(root: Path) -> Callable[[str], bool]:
    """Whether a commit is in the history of the checkout, which the job takes from the trunk."""
    def on_trunk(sha: str) -> bool:
        command = ["git", "-C", str(root), "merge-base", "--is-ancestor", sha, "HEAD"]
        return bool(sha) and subprocess.run(command, capture_output=True, check=False).returncode == 0
    return on_trunk


def proposing_pull(stacks: list[dict], number: int, holds: Callable[[str], bool]) -> int:
    """In the stack that holds pull request `number`, the lowest merged layer whose head holds the opt-in
    commit: the decision's own pull request. `number` itself when no stack holds it."""
    for stack in stacks:
        pulls = stack.get("pull_requests") or []
        if number in [pull["number"] for pull in pulls]:
            for pull in pulls:
                if pull.get("merged_at") and holds(pull["head"]["sha"]):
                    return pull["number"]
    return number


def holds_commit(root: Path, sha: str) -> Callable[[str], bool]:
    def holds(head: str) -> bool:
        command = ["git", "-C", str(root), "merge-base", "--is-ancestor", sha, head]
        return subprocess.run(command, capture_output=True, check=False).returncode == 0
    return holds


def _set_field(lines: list[str], end: int, key: str, value: str) -> None:
    """Replace a top-level frontmatter field, with any continuation lines, by one line."""
    for i in range(1, end):
        if lines[i].startswith(f"{key}:"):
            j = i + 1
            while j < end and lines[j].startswith((" ", "\t")):
                j += 1
            lines[i:j] = [f"{key}: {value}"]
            return
    raise ValueError(f"no top-level `{key}` field")


def accept(text: str, by: str, date: str) -> str:
    lines = text.split("\n")
    _, end = frontmatter(text)
    _set_field(lines, end, "status", "accepted")
    end = frontmatter("\n".join(lines))[1]
    _set_field(lines, end, "decided", date)
    end = frontmatter("\n".join(lines))[1]
    _set_field(lines, end, "by", json.dumps(by))
    return "\n".join(lines)


def _names(pr: object) -> list[int]:
    return pr if isinstance(pr, list) else [pr] if isinstance(pr, int) else []


def _scalar(key: str, value: str) -> str:
    """A commit and a date are written bare, as in the other reviews; text is quoted."""
    return value if key in ("at", "date") else json.dumps(value)


def close_steps(text: str, number: int, review: dict) -> tuple[str, list[str]]:
    """Mark done each step that `number` lands and that no test proves; return the new text and the steps."""
    record, end = frontmatter(text)
    steps = [name for name, step in (record.get("steps") or {}).items()
             if number in _names(step.get("pr")) and not step.get("checks") and not step.get("scenario")
             and step.get("status") != "done"]
    lines = text.split("\n")
    for name in steps:
        start = lines.index(f"  {name}:", 1, end)
        stop = start + 1
        while stop < end and lines[stop].startswith("    "):
            stop += 1
        block = ["    status: done", "    review:"] + [f"      {k}: {_scalar(k, v)}" for k, v in review.items()]
        lines[stop:stop] = block
        end += len(block)
    return "\n".join(lines), steps


def plans(root: Path) -> dict[str, dict]:
    """Each plan's frontmatter on this branch, by name."""
    return {plan.stem: frontmatter(plan.read_text())[0] for plan in sorted((root / PLANS).rglob("*.md"))}


def run(root: Path, api: Callable[[str], object], repo: str, trunk: str, owner: str) -> dict:
    report: dict[str, list] = {"accepted": [], "skipped": []}
    for path in pending(root):
        name = str(path.relative_to(root))
        sha = opt_in_commit(root, path)
        pull = merging_pull(api(f"repos/{repo}/commits/{sha}/pulls"), trunk, in_history(root)) if sha else None  # type: ignore[arg-type]
        if pull is None:
            report["skipped"].append({"decision": name, "reason": f"no pull request merged into {trunk} brought it"})
            continue
        tracked = proposal_pull(frontmatter(path.read_text())[0], plans(root))
        if tracked is not None:
            pull = {**pull, "number": tracked}
        else:
            try:
                stacks: list[dict] = api(f"repos/{repo}/stacks?pull_request={pull['number']}")  # type: ignore[assignment]
            except (LookupError, subprocess.CalledProcessError):
                stacks = []
            pull = {**pull, "number": proposing_pull(stacks, pull["number"], holds_commit(root, sha))}
        full: dict = api(f"repos/{repo}/pulls/{pull['number']}")  # type: ignore[assignment]
        if not full.get("merged_at"):
            report["skipped"].append({"decision": name, "pr": pull["number"],
                                      "reason": f"pull request {pull['number']} is not merged"})
            continue
        login = (full.get("merged_by") or {}).get("login", "")
        if login.lower() != owner.lower():
            report["skipped"].append({"decision": name, "pr": pull["number"], "merged_by": login,
                                      "reason": f"only the owner, {owner}, accepts a decision by merging it"})
            continue
        date = full["merged_at"][:10]
        by = f"{login} accepted it by merging pull request {pull['number']}"
        path.write_text(accept(path.read_text(), by, date))
        decision = frontmatter(path.read_text())[0]["name"]
        review = {"by": login, "note": f"Accepted decision {decision} by merging pull request {pull['number']}.",
                  "at": full["merge_commit_sha"], "date": date, "untestable": UNTESTABLE}
        closed = []
        for plan in sorted((root / PLANS).rglob("*.md")):
            new, steps = close_steps(plan.read_text(), pull["number"], review)
            if steps:
                plan.write_text(new)
                closed += [f"{plan.stem}/{step}" for step in steps]
        report["accepted"].append({"decision": name, "pr": pull["number"], "by": by, "steps": closed})
    return report


def gh_api(path: str) -> object:
    out = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def main() -> int:
    repo = os.environ["GH_REPO"]
    owner = os.environ.get("OWNER") or re.split(r"/", repo)[0]
    report = run(Path.cwd(), gh_api, repo, os.environ.get("DEFAULT_BRANCH", "main"), owner)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
