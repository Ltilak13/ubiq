#!/usr/bin/env python3
"""Run the checks AGENTS.md lists under "Before you finish", in order.

Prints one status line per command and the output of each command that fails, and exits 1 when
any command failed. Each command runs from this checkout's .venv/bin, so the tools match the
worktree. The markdownlint command takes the Markdown files that differ from the base ref and is
skipped when none do.

Usage: finish_checks.py [--base REF]    (REF defaults to origin/main)
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / ".venv" / "bin"

# The commands of the `quality` and `test` jobs of .github/workflows/ci.yml.
COMMANDS: tuple[tuple[str, ...], ...] = (
    ("ruff", "check", "src", "tests", "scripts", ".codex/hooks", "vulture_whitelist.py"),
    ("python", "-m", "mypy"),
    ("vulture",),
    ("python", "scripts/module_map.py", "--check"),
    ("python", "scripts/group_checks.py", "--check"),
    ("python", "-m", "pytest", "-n", "auto", "--dist", "worksteal"),
    ("ubiq", "check"),
    ("ubiq", "maps"),
)
MARKDOWNLINT = ("pre-commit", "run", "markdownlint-cli2", "--files")


def changed_markdown(base: str) -> list[str]:
    """The Markdown files that differ from `base`, committed or not, that still exist."""
    out = subprocess.run(["git", "diff", "--name-only", "--diff-filter=d", base, "--", "*.md"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return out.split()


def run(command: tuple[str, ...]) -> bool:
    """Run one command from .venv/bin; print its status line, and its output when it fails."""
    argv = [str(BIN / command[0]), *command[1:]]
    result = subprocess.run(argv, cwd=ROOT, check=False, capture_output=True, text=True)
    print(f"{'ok  ' if result.returncode == 0 else 'FAIL'} {' '.join(command)}", flush=True)
    if result.returncode:
        print(result.stdout + result.stderr, end="", flush=True)
    return result.returncode == 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", default="origin/main", help="the ref that the Markdown files are compared with")
    args = parser.parse_args(argv)
    if not BIN.is_dir():
        print("No .venv/bin here: run scripts/dev-env.sh first.", file=sys.stderr)
        return 1
    commands = list(COMMANDS)
    files = changed_markdown(args.base)
    if files:
        commands.append((*MARKDOWNLINT, *files))
    else:
        print(f"skip {' '.join(MARKDOWNLINT)} (no Markdown file differs from {args.base})")
    results = [run(command) for command in commands]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
