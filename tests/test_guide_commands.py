"""The guide's command reference names every ubiq subcommand, and no stale section remains."""
import argparse
import re
from pathlib import Path

from ubiq.cli import parser

GUIDE = (Path(__file__).resolve().parent.parent / "docs" / "guide.md").read_text()


def _commands_block() -> str:
    section = GUIDE.split("## Commands and CI", 1)[1]
    return re.search(r"```bash\n(.*?)```", section, re.DOTALL).group(1)


def test_command_block_names_every_subcommand():
    sub = next(a for a in parser()._actions if isinstance(a, argparse._SubParsersAction))
    block = _commands_block()
    missing = [c for c in sub.choices if not re.search(rf"^ubiq {re.escape(c)}\b", block, re.MULTILINE)]
    assert missing == []


def test_guide_has_no_roadmap_or_second_quick_start():
    headings = re.findall(r"^## (.+)$", GUIDE, re.MULTILINE)
    assert "Roadmap" not in headings
    assert not any(h.startswith("Quick start") for h in headings)
    assert "pip install -e /path/to/ubiq" not in GUIDE
