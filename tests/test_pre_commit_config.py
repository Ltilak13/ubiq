"""The pre-commit hooks give human commits the checks that agents and CI run."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _hooks():
    config = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())
    return {hook["id"]: repo for repo in config["repos"] for hook in repo["hooks"]}


def test_commits_run_ubiq_check_and_markdownlint():
    hooks = _hooks()
    assert {"ubiq-check", "markdownlint-cli2"} <= hooks.keys()


def test_agents_and_ci_lint_markdown_through_pre_commit():
    # npx resolves the version at run time and hangs when parallel agents share its cache.
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    agents = (ROOT / "AGENTS.md").read_text()
    for text in (ci, agents):
        assert "pre-commit run markdownlint-cli2" in text
        assert "npx markdownlint-cli2" not in text and "npx --yes" not in text
    assert "scripts/dev-env.sh" in ci
