"""The logical form prototype prints each rule of a module record as a formula (decision 0045).

The prototype lives in docs/research/prototypes/markdown-compiler. It imports compile.py's parsed
rules and prints them; these tests read the worked example, inventory.md, and edited copies of it.
"""

import importlib
import re
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.repo

PROTOTYPE = Path(__file__).resolve().parents[1] / "docs/research/prototypes/markdown-compiler"
INVENTORY = PROTOTYPE / "inventory.md"


@pytest.fixture(scope="module")
def lf():
    sys.path.insert(0, str(PROTOTYPE))
    try:
        yield importlib.import_module("logical_form")
    finally:
        sys.path.remove(str(PROTOTYPE))


def module(lf, path):
    m = sys.modules["compile"].Module(path)
    m.compile()
    assert [d for d in m.diags if not d.warning] == []
    return m


def forms(lf, path):
    return lf.LogicalForm(module(lf, path)).forms()


def declared_terms(m):
    terms = set(m.types) | set(m.errors) | set(m.functions) | set(m.instances)
    for entry in m.types.values():
        terms |= set(entry["schema"].get("properties", {}))
        terms |= set(entry["schema"].get("enum", []))
    for fn in m.functions.values():
        terms |= set(fn.get("params", {}))
    return {"_".join(term.split()) for term in terms}


def test_each_rule_of_the_record_prints_one_formula(lf):
    m = module(lf, INVENTORY)
    printed = forms(lf, INVENTORY)
    assert [(line, sentence) for line, sentence, _ in printed] == m.rules
    assert len(printed) == 5
    for _, sentence, lines in printed:
        assert lines and lines[0].lstrip().lstrip("(").startswith("∀"), sentence


def test_a_formula_names_only_declared_terms_bound_variables_and_the_printers_fixed_words(lf):
    m = module(lf, INVENTORY)
    allowed = declared_terms(m) | lf.FIXED
    for _, sentence, lines in forms(lf, INVENTORY):
        formula = "\n".join(x for x in lines if not x.startswith("Holds by type"))
        for word in re.findall(r"[A-Za-z_]+", formula):
            variable = len(word) == 1
            assert variable or word in allowed, f"{word!r} in the formula of {sentence!r} is not declared"


@pytest.mark.parametrize("old, new", [
    ("When you release the same label again", "When you reserve the same label again"),
    ("The quantity of a reservation is never zero.", "The quantity of a reservation is never negative."),
])
def test_a_one_word_edit_to_a_rule_changes_its_formula_and_no_other(lf, tmp_path, old, new):
    source = INVENTORY.read_text()
    assert source.count(old) == 1
    edited = tmp_path / "inventory.md"
    edited.write_text(source.replace(old, new))
    before, after = forms(lf, INVENTORY), forms(lf, edited)
    changed = [i for i, (b, a) in enumerate(zip(before, after, strict=True)) if b[2] != a[2]]
    assert len(changed) == 1
    assert old.split(",")[0].rstrip(".") in before[changed[0]][1]


def test_the_output_is_deterministic_and_the_generated_file_is_current(lf):
    first = lf.LogicalForm(module(lf, INVENTORY)).text()
    second = lf.LogicalForm(module(lf, INVENTORY)).text()
    assert first == second
    assert (PROTOTYPE / "generated/inventory.logic.txt").read_text() == first
