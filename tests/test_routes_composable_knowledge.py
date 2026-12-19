"""Tests that route criteria of docs/goals/composable-knowledge-goal.md.

AC11: two named dependencies install `skills/guide/`. Moving either checkout to a path
that sorts on the other side keeps the configuration-order winner and the same W004,
which names both owners and the chosen directory.

AC5: the refactor loop on the vendored public collection reduces overlap and changes
check results by the new include edges alone.
"""

import json
import shutil
from pathlib import Path

import pytest
import yaml
from test_installed_collisions import checkout, consumer, run

from ubiq.cli import main


def collision(diagnostics):
    return [d for d in diagnostics if d["code"] == "W004" and "share the name" in d["message"]]


@pytest.mark.parametrize("moved", [0, 1])
def test_moving_either_checkout_keeps_the_winner_and_the_diagnostic(tmp_path, capsys, moved):
    paths = [checkout(tmp_path / "b-one", True), checkout(tmp_path / "c-two", False)]
    before = collision(run(consumer(tmp_path, [("one", paths[0]), ("two", paths[1])]), capsys))
    assert len(before) == 1
    assert "external repository one" in before[0]["message"]
    assert "external repository two" in before[0]["message"]
    assert before[0]["message"].endswith(f"links resolve to {(paths[0] / 'skills/guide').resolve()}")

    target = tmp_path / ("z-moved" if moved == 0 else "a-moved")
    shutil.move(paths[moved], target)
    paths[moved] = target
    shutil.rmtree(tmp_path / "consumer")
    after = collision(run(consumer(tmp_path, [("one", paths[0]), ("two", paths[1])]), capsys))
    assert len(after) == 1
    assert "external repository one" in after[0]["message"]
    assert "external repository two" in after[0]["message"]
    assert after[0]["message"].endswith(f"links resolve to {(paths[0] / 'skills/guide').resolve()}")
    # Both owners are named at their current paths, the loser second.
    first, second = (str((p / "skills/guide").resolve()) for p in paths)
    assert after[0]["message"].index(first) < after[0]["message"].index(second)
    assert after[0]["file"] == second


# AC5: the refactor loop on the vendored public collection. The tracker precondition
# that six skills repeat becomes one part; each copy becomes an include link.
PUBLIC = Path(__file__).parent / "fixtures" / "mattpocock-skills"
PART = "skills/engineering/setup-matt-pocock-skills/parts/tracker-setup.md"
LINK = "../setup-matt-pocock-skills/parts/tracker-setup.md"
SETUP = "If not, tell the user to run `/setup-matt-pocock-skills`."
COPIES = {
    "code-review": ("The issue tracker should have been provided to you. " + SETUP, "tracker"),
    "implement-spec": ("The issue tracker should have been provided to you. " + SETUP, "tracker"),
    "to-spec": ("The issue tracker and triage label vocabulary should have been provided to you. "
                + SETUP, "labels"),
    "to-tickets": ("The issue tracker and triage label vocabulary should have been provided to you. "
                   + SETUP, "labels"),
    "triage": ("The mapping should have been provided to you. " + SETUP, "labels"),
    "wayfinder": ("The issue tracker should have been provided to you. " + SETUP, "tracker"),
}


def public_copy(tmp_path):
    root = tmp_path / "public"
    shutil.copytree(PUBLIC, root)
    config = yaml.safe_load((root / "ubiq.yaml").read_text(encoding="utf-8"))
    config["glossary"].append({"glob": "skills/*/*/parts/*.md", "term_field": "name", "ns": "part"})
    config["edges"] = {"install": ["skills/*/*/SKILL.md"]}
    (root / "ubiq.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    return root


def extract(root):
    part = root / PART
    part.parent.mkdir()
    part.write_text("---\nname: tracker-setup\ninputs:\n  mode: [tracker, labels]\n---\n\n"
                    "The issue tracker, and in `labels` mode the triage label vocabulary, should "
                    "have been provided to you. " + SETUP + "\n", encoding="utf-8")
    for name, (text, mode) in COPIES.items():
        page = root / "skills/engineering" / name / "SKILL.md"
        body = page.read_text(encoding="utf-8")
        assert body.count(text) == 1, name
        page.write_text(body.replace(text, f"Follow [tracker setup]({LINK}) in `{mode}` mode."),
                        encoding="utf-8")


def cli(root, capsys, *argv):
    main([*argv, "--root", str(root), "--json"])
    return json.loads(capsys.readouterr().out)


def findings(root, capsys):
    return sorted((d["code"], d["file"], d["line"], d["message"])
                  for d in cli(root, capsys, "check")["diagnostics"])


def clusters(root, capsys):
    return [sorted(c["records"]) for c in cli(root, capsys, "overlap", "--unit", "paragraph")["clusters"]]


def test_extracting_the_tracker_part_reduces_overlap_and_adds_only_include_edges(tmp_path, capsys):
    root = public_copy(tmp_path)
    before = findings(root, capsys)
    edges_before = cli(root, capsys, "graph")["edges"]
    overlap_before = clusters(root, capsys)
    callers = sorted(f"skill:{n.replace('-', ' ')}" for n in COPIES)
    assert callers in overlap_before

    extract(root)

    assert findings(root, capsys) == before  # same check results
    added = [e for e in cli(root, capsys, "graph")["edges"] if e not in edges_before]
    assert sorted((e["kind"], e["source"], e["target"]) for e in added) == [
        ("include", caller, "part:tracker setup") for caller in callers]
    overlap_after = clusters(root, capsys)
    assert callers not in overlap_after
    assert len(overlap_after) < len(overlap_before)
