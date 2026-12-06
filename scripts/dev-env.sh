#!/usr/bin/env bash
# Sets up .venv in this checkout or worktree and installs ubiq editable from it.
# A venv shared by several worktrees imports whichever worktree ran `pip install -e`
# last, so each worktree gets its own. Safe to run again.
set -euo pipefail

root="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
cd "$root"

[[ -x .venv/bin/python ]] || "${PYTHON:-python3}" -m venv .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -e '.[dev]'

actual="$(.venv/bin/python -c 'import ubiq, pathlib; print(pathlib.Path(ubiq.__file__).resolve().parent)')"
expected="$(cd src/ubiq && pwd -P)"
if [[ "$actual" != "$expected" ]]; then
  echo "dev-env: .venv imports ubiq from $actual, expected $expected" >&2
  exit 1
fi
# Fetch the pinned hook tools now, under pre-commit's lock, so linting needs no network.
.venv/bin/pre-commit install-hooks
echo "dev-env: ready. Use .venv/bin/python, .venv/bin/ubiq, and .venv/bin/pre-commit."
