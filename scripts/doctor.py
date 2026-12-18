"""Fail when the running ubiq is not imported from this checkout's src/.

A virtual environment shared by several worktrees imports whichever worktree ran
`pip install -e` last, so its tests check another tree. scripts/dev-env.sh runs this
after it installs ubiq into the worktree's own .venv:

    .venv/bin/python scripts/doctor.py --root .

It also fails when the git identity that a commit in the checkout would use fails
check_commit_authors.py, the rule CI applies to every commit of a pull request.

A CI job commits nothing and sets no identity, so the identity check is skipped when the CI
environment variable is set. check_commit_authors.py checks the commits of the pull request there.

It exits 0 when ubiq imports from the checkout that holds --root and the identity passes,
or when no checkout holds it, and 1 when another install shadows the checkout or the
identity names an agent or is unset.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from check_commit_authors import names_agent

import ubiq

IDENTITY_FIX = (
    "Set your own identity in this checkout: "
    "git config user.name 'Your Name' && git config user.email you@example.com "
    "(AGENTS.md: author commits as the user)."
)


def identity_problem(checkout: Path) -> str | None:
    """Return why the git identity in `checkout` would fail check_commit_authors.py, or None."""
    ident = subprocess.run(
        ["git", "var", "GIT_AUTHOR_IDENT"], cwd=checkout, check=False, capture_output=True, text=True,
    )
    if ident.returncode != 0:
        return f"no git author identity is set ({ident.stderr.strip()})."
    name, _, rest = ident.stdout.strip().partition(" <")
    email = rest.partition(">")[0]
    if names_agent(name, email):
        return f"git author {name} <{email}> names an agent, so CI rejects the commit."
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="a directory inside the checkout to check (default: .)")
    args = parser.parse_args(argv)
    running = Path(ubiq.__file__).resolve().parent
    start = Path(args.root).resolve()
    checkout = next((d for d in (start, *start.parents) if (d / "src" / "ubiq" / "__init__.py").is_file()), None)
    if checkout is None:
        print(f"doctor: no ubiq checkout at or above {start}; ubiq imports from {running}")
        return 0
    expected = (checkout / "src" / "ubiq").resolve()
    if running != expected:
        print(f"doctor: ubiq imports from {running}, expected {expected}. "
              "Another install shadows this checkout; run scripts/dev-env.sh.", file=sys.stderr)
        return 1
    problem = None if os.environ.get("CI") else identity_problem(checkout)
    if problem:
        print(f"doctor: {problem} {IDENTITY_FIX}", file=sys.stderr)
        return 1
    print(f"doctor: ok, ubiq imports from {running}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
