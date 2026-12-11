#!/usr/bin/env python3
"""Blocks shell commands that write GitHub issues by hand, because the sync owns issues (AGENTS.md).

Claude Code and Codex run this as a PreToolUse hook on their shell tool. It reads the hook
payload on stdin, finds each `gh` call in `tool_input.command`, and exits 2 with the reason on
stderr when one writes an issue. Both harnesses block the call and show the agent that reason.

It blocks `gh issue` subcommands other than `view`, `list`, and `status`; `gh api` calls that
write to `repos/<owner>/<repo>/issues...` (an explicit non-GET method, or a field or input flag,
which makes gh send POST); and GraphQL mutations that write issues, labels, or comments.

A pull request's labels and conversation comments share `/issues/<n>/labels` and
`/issues/<n>/comments` in the REST API, and the hook cannot tell a pull request number from an
issue number without a network call, so it blocks those paths for both. `gh pr edit --add-label`
and `gh pr comment` stay allowed.
"""

import json
import re
import shlex
import sys

REASON = """\
Blocked: this command writes a GitHub issue by hand.
AGENTS.md: never open, close, label, or edit a GitHub issue by hand. Change the record
(goal, plan, feature, or decision) instead; `ubiq sync github` acts on main once the record
lands there. An issue written by hand for a record that is not on main shows up as unbacked
drift and fails CI on every pull request. See AGENTS.md and docs/github-sync.md.
Reads (`gh issue view|list`, `gh api` GETs) and pull request writes (`gh pr ...`,
`repos/<owner>/<repo>/pulls...`) are allowed."""

ISSUE_READS = {"view", "list", "status"}
ISSUES_PATH = re.compile(r"(^|/)repos/[^/\s]+/[^/\s]+/issues(/|\?|$)")
ISSUE_MUTATION = re.compile(
    r"\b(create|update|close|reopen|delete|transfer|pin|unpin)Issue\b"
    r"|\b(add|remove|reprioritize)SubIssue\b|\b(add|remove|clear)LabelsFromLabelable\b"
    r"|\baddLabelsToLabelable\b|\b(addComment|updateIssueComment|deleteIssueComment|lockLockable|unlockLockable)\b"
)
SEPARATORS = {";", "&", "&&", "|", "||", "|&", "(", ")", "\n", ";;"}
# gh api flags that take a value, so the value is not the endpoint.
API_VALUE_FLAGS = {"-X", "--method", "-f", "--raw-field", "-F", "--field", "-H", "--header", "--input",
                   "-q", "--jq", "-t", "--template", "--hostname", "--cache", "-p", "--preview"}
FIELD_FLAGS = ("-f", "-F", "--field", "--raw-field", "--input")
SHELLS = {"sh", "bash", "zsh", "dash"}


def tokens(command: str) -> list[str]:
    """Shell words and control operators; newlines and backticks separate commands too."""
    lexer = shlex.shlex(command.replace("`", "\n"), posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:  # An unbalanced quote: fall back to words, which still finds plain `gh` calls.
        return command.replace("\n", " ; ").split()


def segments(words: list[str]) -> list[list[str]]:
    parts: list[list[str]] = [[]]
    for word in words:
        if word in SEPARATORS or set(word) <= set(";&|()\n"):
            parts.append([])
        else:
            parts[-1].append(word)
    return [p for p in parts if p]


def api_writes_issue(args: list[str]) -> bool:
    method, fields, endpoint, graphql_query = None, False, None, ""
    i = 0
    while i < len(args):
        arg = args[i]
        name, eq, value = arg.partition("=")
        if arg.startswith("--") and eq:
            pass
        elif arg in API_VALUE_FLAGS:
            name, value = arg, args[i + 1] if i + 1 < len(args) else ""
            i += 1
        elif re.fullmatch(r"-[XfFHqtp].+", arg):
            name, value = arg[:2], arg[2:]
        else:
            name, value = arg, ""
            if not arg.startswith("-") and endpoint is None:
                endpoint = arg
        if name in ("-X", "--method"):
            method = value.upper()
        elif name in FIELD_FLAGS:
            fields = True
            if value.startswith("query="):
                graphql_query += value
        i += 1
    if endpoint == "graphql":
        return bool(re.search(r"\bmutation\b", graphql_query) and ISSUE_MUTATION.search(graphql_query))
    if endpoint is None or not ISSUES_PATH.search(endpoint):
        return False
    if method is None:
        method = "POST" if fields else "GET"
    return method not in ("GET", "HEAD")


def writes_issue(command: str, depth: int = 0) -> bool:
    for words in segments(tokens(command)):
        for at, word in enumerate(words):
            base = word.rsplit("/", 1)[-1]
            if (base in SHELLS and depth < 3 and words[at + 1:at + 2] == ["-c"] and len(words) > at + 2
                    and writes_issue(words[at + 2], depth + 1)):
                return True
            if base in ("gh", "gh.exe"):
                rest = words[at + 1:]
                if rest[:1] == ["issue"] and issue_subcommand(rest[1:]) not in ISSUE_READS:
                    return True
                if rest[:1] == ["api"] and api_writes_issue(rest[1:]):
                    return True
    return False


def issue_subcommand(args: list[str]) -> str:
    """The `gh issue` subcommand, skipping a leading `-R/--repo` flag and its value."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in ("-R", "--repo") else 1
    return args[i] if i < len(args) else "list"


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    command = (payload.get("tool_input") or {}).get("command", "")
    if isinstance(command, list):
        command = shlex.join(str(c) for c in command)
    if isinstance(command, str) and writes_issue(command):
        print(REASON, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
