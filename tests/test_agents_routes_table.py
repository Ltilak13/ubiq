"""AGENTS.md's routing table is a checked table: each row is a `routes` edge of the agents record."""

import io
import json
import shutil
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from ubiq.checked.tables import TABLE
from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[1]


def w023(root):
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(io.StringIO()):
        main(["check", "--root", str(root), "--json"])
    return [d for d in json.loads(out.getvalue())["diagnostics"] if d["code"] == "W023"]


@pytest.mark.repo
def test_the_agents_table_is_marked_and_current():
    [block] = TABLE.parse((ROOT / "AGENTS.md").read_text())
    assert block.attrs == {"source": "self", "edges": "Read first=routes", "complete": "true"}
    assert w023(ROOT) == []


@pytest.mark.repo
def test_a_route_the_table_lacks_and_a_row_the_frontmatter_lacks_are_reported(tmp_path):
    shutil.copytree(ROOT, tmp_path / "r", ignore=shutil.ignore_patterns(".git", ".venv", "__pycache__", "*.egg-info", ".*_cache", "tests", "node_modules"))
    agents = tmp_path / "r/AGENTS.md"
    text = agents.read_text()
    agents.write_text(text.replace("policy:goal evidence policy, ", ""))
    [row] = w023(tmp_path / "r")
    assert "no routes edge from agents:agents to policy:goal evidence policy" in row["message"]
    agents.write_text(text.replace("routes: [part:adding work, ", "routes: ["))
    [row] = w023(tmp_path / "r")
    assert "no routes edge from agents:agents to part:adding work" in row["message"]
    agents.write_text(text.replace("[Stacks](docs/agents/stacks.md)", "[Stacks](docs/github-sync.md)"))
    [row] = w023(tmp_path / "r")
    assert "missing routes edge from agents:agents to part:cloud stacks" in row["message"]
