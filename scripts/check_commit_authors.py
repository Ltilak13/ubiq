"""Check that no commit of a pull request is authored by, or credits, an AI agent.

Usage: check_commit_authors.py BASE HEAD, or check_commit_authors.py --message FILE.
The second form is the pre-commit `commit-msg` hook: it reads only the message in FILE
and fails on a Co-Authored-By trailer that names an agent. The first reads the commits in BASE..HEAD,
which are the commits of the pull request and not history on main. Both exit 1 when
a commit author (first form only) or a Co-Authored-By trailer names an agent (AGENTS.md rule).
"""

import re
import subprocess
import sys

AGENT = re.compile(r"claude|anthropic|codex|openai|chatgpt|copilot|cursor|gemini|\bgpt\b", re.IGNORECASE)
TRAILER = re.compile(r"^co-authored-by:\s*(.*)$", re.IGNORECASE)
SEP = "\x1e"


def names_agent(name: str, email: str) -> bool:
    """Return whether a git author name or email names an agent. The one rule for authors."""
    return bool(AGENT.search(name) or AGENT.search(email))


def violations(log: str) -> list[str]:
    """Return one message per commit in `git log --format=%H%x1f%an%x1f%ae%x1f%B%x1e` output."""
    found = []
    for record in log.split(SEP):
        if not record.strip():
            continue
        sha, name, email, body = record.strip("\n").split("\x1f", 3)
        short = sha[:9]
        if names_agent(name, email):
            found.append(f"{short}: author {name} <{email}> names an agent")
        found += [f"{short}: {problem}" for problem in trailer_violations(body)]
    return found


def trailer_violations(body: str) -> list[str]:
    """One message per Co-Authored-By trailer in a commit message `body` that names an agent."""
    found = []
    for line in body.splitlines():
        match = TRAILER.match(line.strip())
        if match and AGENT.search(match.group(1)):
            found.append(f"trailer names an agent: {line.strip()}")
    return found


def check_message(path: str) -> int:
    """Exit status for the commit message in the file at `path`: 1 when a trailer names an agent."""
    with open(path, encoding="utf-8") as message:
        found = trailer_violations(message.read())
    if not found:
        return 0
    print("\n".join(found), file=sys.stderr)
    print("AGENTS.md: end an agent's commit with only a `Claude-Session:` line; no Co-Authored-By trailer.",
          file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "--message":
        return check_message(argv[2])
    if len(argv) != 3:
        print("Usage: check_commit_authors.py BASE HEAD", file=sys.stderr)
        return 2
    log = subprocess.run(
        ["git", "log", "--no-merges", "--format=%H%x1f%an%x1f%ae%x1f%B%x1e", f"{argv[1]}..{argv[2]}"],
        check=True, capture_output=True, text=True,
    ).stdout
    found = violations(log)
    if not found:
        print("No commit author or trailer names an agent.")
        return 0
    print("\n".join(found), file=sys.stderr)
    print("AGENTS.md: author commits as the user and add no AI Co-Authored-By trailer.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
