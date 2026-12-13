"""The agent shell hook blocks hand-written GitHub issue changes and allows reads and pull request writes.

AGENTS.md says never to open, close, label, or edit a GitHub issue by hand: the sync acts on main.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".codex/hooks/block-issue-writes.py"

BLOCKED = [
    "gh issue create --title x --body y",
    "gh issue edit 5 --add-label bug",
    "gh issue close 5",
    "gh issue reopen 5",
    "gh issue delete 5 --yes",
    "gh issue comment 5 --body hi",
    "gh issue lock 5",
    "gh issue transfer 5 o/other",
    "gh issue pin 5",
    "gh issue -R o/r create -t x -b y",
    "/usr/bin/gh issue close 5",
    "cd /tmp && gh issue create -t x -b y",
    "echo hi | gh issue comment 5 --body-file -",
    "git status\ngh issue close 5",
    "out=$(gh issue create -t x -b y)",
    "bash -c 'gh issue close 5'",
    "GH_TOKEN=x gh issue close 5",
    "gh api repos/o/r/issues -f title=x",
    "gh api /repos/o/r/issues -F title=x",
    "gh api repos/{owner}/{repo}/issues --field title=x",
    "gh api repos/o/r/issues --raw-field=title=x",
    "gh api repos/o/r/issues --input body.json",
    "gh api -X PATCH repos/o/r/issues/5 -f state=closed",
    "gh api --method=PATCH repos/o/r/issues/5",
    "gh api -XDELETE repos/o/r/issues/5/labels/bug",
    "gh api --method DELETE repos/o/r/issues/comments/9",
    "gh api repos/o/r/issues/5/comments -f body=hi",
    "gh api repos/o/r/issues/5/labels -f 'labels[]=bug'",
    "gh api -X PUT repos/o/r/issues/5/lock",
    "gh api repos/o/r/issues/5/sub_issues -F sub_issue_id=7",
    "gh api repos/o/r/issues/5/dependencies/blocked_by -F issue_id=7",
    "gh api https://api.github.com/repos/o/r/issues -f title=x",
    "gh api graphql -f query='mutation { createIssue(input: {repositoryId: \"R\", title: \"x\"}) { issue { id } } }'",
    "gh api graphql -f query='mutation { closeIssue(input: {issueId: \"I\"}) { clientMutationId } }'",
]

ALLOWED = [
    "gh issue view 5",
    "gh issue list --state open",
    "gh issue status",
    "gh issue view 5 --json title --jq .title",
    "gh api repos/o/r/issues/5",
    "gh api repos/o/r/issues/5 --jq .title",
    "gh api repos/o/r/issues --paginate -q '.[].number'",
    "gh api -X GET repos/o/r/issues -f state=open",
    "gh api repos/o/r/issues/5/comments",
    "gh api -H 'Accept: application/vnd.github+json' repos/o/r/issues/5/labels",
    "gh api repos/o/r/pulls -f title=t -f head=b -f base=main -F body=@pr.md",
    "gh api -X PATCH repos/o/r/pulls/5 -f title=t",
    "gh api repos/o/r/pulls/5/comments -f body=see repos/o/r/issues/1",
    "gh api repos/o/r/pulls -f body='closes repos/o/r/issues/5'",
    "gh pr comment 5 --body hi",
    "gh pr edit 5 --add-label bug",
    "gh api graphql -f query='query { repository(owner: \"o\", name: \"r\") { issues(first: 5) { nodes { title } } } }'",
    "git commit -m 'gh issue create is blocked'",
    "grep -rn 'gh issue close' docs",
    "ubiq sync github --check",
    "ls",
    "",
]


def _run(command: object) -> subprocess.CompletedProcess:
    payload = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}
    return subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(payload), text=True,
                          capture_output=True, check=False)


@pytest.mark.parametrize("command", BLOCKED)
def test_a_hand_written_issue_change_is_blocked_with_the_reason(command):
    result = _run(command)
    assert result.returncode == 2, command
    assert "AGENTS.md" in result.stderr and "Change the record" in result.stderr


@pytest.mark.parametrize("command", ALLOWED)
def test_reads_and_pull_request_writes_are_allowed(command):
    result = _run(command)
    assert (result.returncode, result.stderr) == (0, ""), command


def test_a_payload_that_is_not_json_is_allowed():
    result = subprocess.run([sys.executable, "-I", str(HOOK)], input="not json", text=True,
                            capture_output=True, check=False)
    assert result.returncode == 0


@pytest.mark.repo
@pytest.mark.parametrize("settings, matcher", [(".claude/settings.json", "Bash"), (".codex/hooks.json", "^Bash$")])
def test_the_agent_shell_hooks_run_the_issue_write_hook(settings, matcher):
    hooks = json.loads((ROOT / settings).read_text())["hooks"]["PreToolUse"]
    commands = [h["command"] for entry in hooks if entry["matcher"] == matcher for h in entry["hooks"]]
    assert any(c.startswith("python3 -I ") and c.rstrip('"').endswith("/.codex/hooks/block-issue-writes.py")
               for c in commands), commands
