"""The fact homes policy and the glossary describe what exists, not what is planned."""
import argparse
import re
from pathlib import Path

from ubiq.cli import parser

ROOT = Path(__file__).resolve().parent.parent
POLICY = (ROOT / "docs" / "policies" / "fact-homes.md").read_text()


def test_policy_has_no_stale_diagram_claims():
    assert "Until [#59]" not in POLICY
    assert "in the [README]" not in POLICY


def test_policy_names_the_diagram_checks():
    for code in ("W009", "W015", "W016"):
        assert code in POLICY


def test_unbuilt_decision_is_a_closing_note():
    assert POLICY.index("## Pending change") > POLICY.index("## What is checked today")
    assert POLICY.index("0008") > POLICY.index("## What is checked today")


def test_glossary_names_only_existing_commands():
    sub = next(a for a in parser()._actions if isinstance(a, argparse._SubParsersAction))
    for path in (ROOT / "glossary").glob("*.md"):
        for cmd in re.findall(r"`ubiq ([a-z-]+)", path.read_text()):
            assert cmd in sub.choices, f"{path.name}: ubiq {cmd}"
