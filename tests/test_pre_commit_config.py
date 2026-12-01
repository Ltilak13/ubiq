"""The pre-commit hooks give human commits the checks that agents and CI run."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _hooks():
    config = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())
    return {hook["id"]: repo for repo in config["repos"] for hook in repo["hooks"]}


def test_commits_run_ubiq_check_and_markdownlint():
    hooks = _hooks()
    assert {"ubiq-check", "markdownlint-cli2"} <= hooks.keys()


def test_markdownlint_version_matches_ci():
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    pinned = re.search(r"markdownlint-cli2@(\d+\.\d+\.\d+)", ci)
    assert pinned, "ci.yml no longer pins markdownlint-cli2"
    assert _hooks()["markdownlint-cli2"]["rev"] == f"v{pinned.group(1)}"
