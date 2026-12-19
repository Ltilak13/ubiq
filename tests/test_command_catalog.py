"""The command catalog (decision 0035) groups and orders the commands for `--help`, the guide and `adoption --plan`."""
import json

from ubiq import commands
from ubiq.cli import main

CATALOG = {
    "groups": [{"name": "late", "heading": "Late"}, {"name": "early", "heading": "Early"}],
    "commands": [
        {"name": "zeta", "group": "early", "implements": ["second"]},
        {"name": "beta", "group": "early"},
        {"name": "alpha", "group": "early", "implements": ["third", "first"]},
        {"name": "omega", "group": "early", "implements": ["first"]},
        {"name": "gamma", "group": "late", "implements": ["planned"]},
        {"name": "delta", "group": "late", "implements": ["third"]},
    ],
}


def test_commands_sort_by_the_adoption_position_of_their_earliest_feature_then_by_name():
    groups = commands.arrange(CATALOG, {"first": 1, "second": 2, "third": 3})
    assert [(g.heading, [c.name for c in g.commands]) for g in groups] == [
        ("Late", ["delta", "gamma"]), ("Early", ["alpha", "omega", "zeta", "beta"])]
    assert commands.implementers(groups) == {
        "third": ("delta", "alpha"), "planned": ("gamma",), "first": ("alpha", "omega"), "second": ("zeta",)}


def test_adoption_plan_names_the_commands_that_implement_each_feature(capsys):
    assert main(["adoption", "--plan", "--json"]) == 0
    features = {f["name"]: f["commands"] for f in json.loads(capsys.readouterr().out)["features"]}
    assert features["glossary"] == ["init", "check", "terms"]
    assert features["vale-export"] == []
    assert main(["adoption", "--plan"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].endswith("Run `ubiq init`, `ubiq check`, `ubiq terms`.")
    assert not any("Run " in line for line in lines if " vale-export " in line)
