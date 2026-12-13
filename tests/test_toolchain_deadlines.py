"""The toolchain deadlines CI warns about stay cleared: license string, pinned actions, updater."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")


@pytest.mark.repo
def test_license_is_an_spdx_string_read_by_the_required_setuptools():
    text = (ROOT / "pyproject.toml").read_text()
    assert re.search(r'^license = "MIT"$', text, re.MULTILINE)
    assert int(re.search(r'"setuptools>=(\d+)', text).group(1)) >= 77


@pytest.mark.repo
@pytest.mark.parametrize("path", sorted((ROOT / ".github/workflows").glob("*.yml")), ids=lambda p: p.name)
def test_remote_actions_are_pinned_by_commit(path):
    uses = re.findall(r"^\s*-?\s*uses:\s*(\S+)", path.read_text(), re.MULTILINE)
    remote = [u for u in uses if not u.startswith("./")]
    assert [u for u in remote if not PINNED.match(u)] == []


@pytest.mark.repo
def test_an_updater_covers_github_actions():
    config = yaml.safe_load((ROOT / ".github/dependabot.yml").read_text())
    assert any(u["package-ecosystem"] == "github-actions" for u in config["updates"])
