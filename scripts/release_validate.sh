#!/usr/bin/env bash
# The validation of the Release workflow, shared with the release dry run.
# Run from the repository root after the version and pins are set.
set -euo pipefail
results="${RUNNER_TEMP:-${TMPDIR:-/tmp}}/adoption-results.json"
python -m pip install -e ".[dev]" build twine
python -m mypy
ruff check src tests scripts .codex/hooks vulture_whitelist.py
python -m pytest tests/ -q -p ubiq.pytest_plugin --ubiq-results "$results"
ubiq check
python -m build
python -m twine check --strict dist/*
