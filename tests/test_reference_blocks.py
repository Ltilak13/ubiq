"""W021: the command and feature lists in the docs are generated and checked."""
import argparse
from pathlib import Path

import pytest

from ubiq.build import check
from ubiq.cli import main, parser
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.reference_blocks import REFERENCE, generate

ROOT = Path(__file__).resolve().parent.parent


def test_every_subcommand_is_in_the_generated_command_list():
    rows = generate("commands", ROOT / "docs/guide.md", Index(load_config(ROOT)))
    names = {line.split("`")[1].removeprefix("ubiq ") for line in rows[2:]}
    choices = next(a.choices for a in parser()._actions if hasattr(a, "choices") and a.choices)
    assert names == set(choices)


@pytest.mark.repo
def test_repository_docs_hold_current_reference_blocks():
    views = {block.attrs["view"] for doc in ("docs/guide.md", "docs/features.md")
             for block in REFERENCE.parse((ROOT / doc).read_text())}
    assert views == {"commands", "features"}
    assert [d for d in check(ROOT).diagnostics if d.code == "W021"] == []


def test_a_stale_reference_block_is_reported_and_maps_write_repairs_it(tmp_path, capsys):
    (tmp_path / "ubiq.yaml").write_text("docs: ['*.md']\n")
    doc = tmp_path / "doc.md"
    doc.write_text("# Doc\n\n<!-- ubiq:reference view=commands -->\nold\n<!-- /ubiq:reference -->\n")
    assert [d.code for d in check(tmp_path).diagnostics] == ["W021"]
    assert main(["maps", "--root", str(tmp_path), "--write"]) == 0
    assert "| `ubiq check` |" in doc.read_text()
    assert [d for d in check(tmp_path).diagnostics if d.code == "W021"] == []


def _options_by_level(node, seen=()):
    """Yield (path, option string, default) for each option, with the options of the levels above it."""
    for action in node._actions:
        if isinstance(action, argparse._SubParsersAction):
            for name, child in action.choices.items():
                yield from _options_by_level(child, (*seen, name))
        elif action.option_strings and "--help" not in action.option_strings:
            yield seen, action.option_strings[0], action.default


def test_no_option_is_defined_at_two_levels_without_a_suppressed_default():
    """An inner default overwrites the value parsed at the outer level (`sync-root-flag`)."""
    options = list(_options_by_level(parser()))
    assert any(len(path) == 2 for path, _, _ in options)
    clashes = [(path, option) for path, option, default in options
               if default is not argparse.SUPPRESS
               and any(len(other) < len(path) and path[:len(other)] == other and name == option
                       for other, name, _ in options)]
    assert clashes == []
