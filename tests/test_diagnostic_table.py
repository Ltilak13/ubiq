"""The diagnostic codes are defined once, in `ubiq.codes`; the spec, the help, and the features are pinned to it."""

import ast
import re
from pathlib import Path

import pytest

from ubiq import codes
from ubiq.base import Diagnostic
from ubiq.build import build
from ubiq.cli import main
from ubiq.plan import load_features
from ubiq.reference_blocks import check as check_reference_blocks
from ubiq.reference_blocks import generate

pytestmark = pytest.mark.repo

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "spec.md"
# Registered codes that nothing emits yet. Add one here to reserve it; none today.
RESERVED: set[str] = set()


def emitted() -> set[str]:
    """Every string literal of `src/ubiq` that is a diagnostic code, outside the registry itself."""
    found: set[str] = set()
    for path in (ROOT / "src" / "ubiq").glob("*.py"):
        if path.name == "codes.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.fullmatch(r"[EW]\d{3}", node.value):
                found.add(node.value)
    return found


def test_the_registry_is_sorted_and_each_entry_is_one_diagnostic():
    keys = [(c.code, c.name) for c in codes.CODES]
    assert keys == sorted(keys)
    assert len(set(keys)) == len(keys)
    for entry in codes.CODES:
        assert re.fullmatch(r"[EW]\d{3}", entry.code), entry
        assert re.fullmatch(r"[a-z]+(-[a-z]+)*", entry.name), entry
        assert entry.meaning and "|" not in entry.meaning and "\n" not in entry.meaning, entry
    # Two unrelated diagnostics share W021 today: say so here, so a third one fails.
    shared = {code for code in {c.code for c in codes.CODES} if sum(c.code == code for c in codes.CODES) > 1}
    assert shared == {"W021"}


def test_severity_is_the_one_a_diagnostic_takes_by_default():
    for entry in codes.CODES:
        assert entry.severity == Diagnostic(entry.code, "m", Path("f")).label, entry.code


def test_every_emitted_code_is_registered_and_every_registered_code_is_emitted():
    registered = {c.code for c in codes.CODES}
    assert emitted() - registered == set(), "emitted but not in ubiq.codes"
    assert registered - emitted() - RESERVED == set(), "in ubiq.codes but never emitted"
    assert RESERVED <= registered


def test_every_code_a_feature_lists_is_registered_and_every_code_has_an_owner():
    registered = {c.code for c in codes.CODES}
    features = load_features(index=build(ROOT).index)
    listed = {code for feature in features for code in feature.codes}
    assert listed - registered == set()
    assert registered - listed == set(), "a code that no feature record lists in `codes:`"


def test_the_spec_table_is_the_registry():
    text = SPEC.read_text(encoding="utf-8")
    assert "<!-- ubiq:reference view=diagnostics -->" in text
    index = build(ROOT).index
    assert check_reference_blocks([SPEC], index) == []
    rows = generate("diagnostics", SPEC, index)
    assert rows[0] == "| Code | Name | Severity | Meaning |"
    assert len(rows) == len(codes.CODES) + 2
    block = text.split("<!-- ubiq:reference view=diagnostics -->", 1)[1].split("<!-- /ubiq:reference -->", 1)[0]
    assert [line for line in block.splitlines() if line] == rows


def test_check_help_lists_every_code(capsys):
    with pytest.raises(SystemExit):
        main(["check", "--help"])
    out = capsys.readouterr().out
    for entry in codes.CODES:
        assert re.search(rf"^\s+{entry.code} {entry.name}\b", out, re.MULTILINE), entry.code
