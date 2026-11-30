"""Installed directory names that collide across checkouts resolve by configuration order."""

import json

import pytest
import yaml
from test_graph import CFG, repo, skill

from ubiq.cli import main

LINK = "See [policy](../guide/SKILL.md#release-policy)."
ORDERINGS = [("a-first", "z-second"), ("z-first", "a-second")]


def checkout(path, with_heading):
    path.mkdir()
    body = "## Release policy\n\nText." if with_heading else "Plain."
    repo(path, {"skills/guide/SKILL.md": skill("guide", body)})
    return path


def consumer(tmp_path, entries, local_guide=False):
    root = tmp_path / "consumer"
    root.mkdir()
    config = yaml.safe_load(CFG)
    config["edges"]["external"] = [{"name": n, "path": str(p), "required": True} for n, p in entries]
    docs = {"skills/use/SKILL.md": skill("use", LINK)}
    if local_guide:
        docs["skills/guide/SKILL.md"] = skill("guide", "Local.")
    repo(root, docs, yaml.safe_dump(config))
    return root


def run(root, capsys):
    main(["check", "--root", str(root), "--json"])
    return json.loads(capsys.readouterr().out)["diagnostics"]


@pytest.mark.parametrize("first_dir,second_dir", ORDERINGS)
def test_configuration_order_wins_regardless_of_path(tmp_path, capsys, first_dir, second_dir):
    first = checkout(tmp_path / first_dir, True)
    second = checkout(tmp_path / second_dir, False)
    root = consumer(tmp_path, [("one", first), ("two", second)])
    messages = [d["message"] for d in run(root, capsys) if d["code"] == "W004"]
    assert len(messages) == 1
    assert "external repository one" in messages[0] and "external repository two" in messages[0]
    assert messages[0].endswith(f"links resolve to {(first / 'skills/guide').resolve()}")


@pytest.mark.parametrize("first_dir,second_dir", ORDERINGS)
def test_winner_without_heading_reports_fragment_in_both_orderings(tmp_path, capsys, first_dir, second_dir):
    first = checkout(tmp_path / first_dir, False)
    second = checkout(tmp_path / second_dir, True)
    root = consumer(tmp_path, [("one", first), ("two", second)])
    assert any("release-policy" in d["message"] for d in run(root, capsys) if d["code"] == "W004")


@pytest.mark.parametrize("first_dir,second_dir", ORDERINGS)
def test_winner_with_heading_has_no_fragment_warning(tmp_path, capsys, first_dir, second_dir):
    first = checkout(tmp_path / first_dir, True)
    second = checkout(tmp_path / second_dir, False)
    root = consumer(tmp_path, [("one", first), ("two", second)])
    assert not any("release-policy" in d["message"] for d in run(root, capsys))


def test_local_directory_overrides_without_collision(tmp_path, capsys):
    first = checkout(tmp_path / "a", False)
    root = consumer(tmp_path, [("one", first)], local_guide=True)
    assert not any("share the name" in d["message"] for d in run(root, capsys))
