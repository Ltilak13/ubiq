#!/usr/bin/env bash
# Sets up .venv in this checkout or worktree and installs ubiq editable from it.
# A venv shared by several worktrees imports whichever worktree ran `pip install -e`
# last, so each worktree gets its own. Safe to run again.
set -euo pipefail

root="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
cd "$root"

# Recreate the venv if it is missing or its base Python is gone.
.venv/bin/python -c '' 2>/dev/null || "${PYTHON:-python3}" -m venv --clear .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -e '.[dev]'

# Install the commit-msg hook, which rejects an AI Co-Authored-By trailer.
.venv/bin/pre-commit install --hook-type commit-msg

.venv/bin/python scripts/doctor.py --root "$root"
echo "dev-env: ready. Use .venv/bin/python, .venv/bin/ubiq, and .venv/bin/pre-commit."
