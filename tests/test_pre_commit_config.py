"""The pre-commit hooks give human commits the checks that agents and CI run."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
NPX_MARKDOWNLINT = re.compile(r"npx\s+(-\S+\s+)*markdownlint")


def _hooks():
    config = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())
    return {hook["id"]: repo for repo in config["repos"] for hook in repo["hooks"]}


def test_commits_run_ubiq_check_and_markdownlint():
    hooks = _hooks()
    assert {"ubiq-check", "markdownlint-cli2"} <= hooks.keys()


@pytest.mark.repo
def test_agents_and_ci_lint_markdown_through_pre_commit():
    # npx resolves the version at run time and hangs when parallel agents share its cache.
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    agents = (ROOT / "AGENTS.md").read_text()
    for text in (ci, agents):
        assert "pre-commit run markdownlint-cli2" in text
        assert not NPX_MARKDOWNLINT.search(text)
    assert "scripts/dev-env.sh" in ci


def test_npx_pattern_catches_flags():
    for command in ("npx markdownlint-cli2", "npx -y markdownlint-cli2", "npx --yes markdownlint-cli2@0.23.2"):
        assert NPX_MARKDOWNLINT.search(command)


def _local_hooks():
    config = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())
    return [hook for repo in config["repos"] if repo["repo"] == "local" for hook in repo["hooks"]]


@pytest.mark.repo
def test_commits_rewrite_stale_record_maps_before_ubiq_check():
    """maps-pre-commit: the hook writes maps, so `ubiq check` after it sees the rewrite. Maps link to
    cited test lines, so a Python change runs it too. The offered hook runs the same command."""
    hooks = {hook["id"]: hook for hook in _local_hooks()}
    assert hooks["ubiq-maps"]["entry"] == "ubiq maps --write"
    assert "python" in hooks["ubiq-maps"]["types_or"] and hooks["ubiq-maps"]["pass_filenames"] is False
    order = [hook["id"] for hook in _local_hooks()]
    assert order.index("ubiq-maps") < order.index("ubiq-check")
    offered = {hook["id"]: hook for hook in yaml.safe_load((ROOT / ".pre-commit-hooks.yaml").read_text())}
    assert offered["ubiq-maps"]["entry"] == "ubiq maps --write"


@pytest.mark.repo
def test_ci_fails_on_a_stale_record_map():
    """CI runs `ubiq maps` without `--write`, which exits 1 when a map is stale."""
    steps = [step.get("run", "") for job in yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
             ["jobs"].values() for step in job.get("steps", [])]
    assert "ubiq maps" in steps


@pytest.mark.repo
def test_the_hook_rewrites_a_stale_map_that_the_ci_command_reports(tmp_path):
    from test_dogfood_diagrams import (
        STALE_PREREQUISITES,
        _copy_pilot,
        maps,
        replace_once,
    )

    _copy_pilot(ROOT, tmp_path)
    plan = tmp_path / "docs/plans/no-code-dogfood.md"
    plan.write_text(replace_once(plan.read_text(), *STALE_PREREQUISITES))
    command = {h["id"]: h for h in _local_hooks()}["ubiq-maps"]["entry"].split()
    assert command[:2] == ["ubiq", "maps"]
    assert maps(tmp_path)[0] == 1  # what CI runs fails on the stale map
    status, out, _ = maps(tmp_path, *command[2:])
    assert status == 0 and "updated: docs/plans/no-code-dogfood.md" in out
    assert maps(tmp_path)[0] == 0
