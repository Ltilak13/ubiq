"""The English source prototype of decision 0008 derives a module record's frontmatter from its English.

english_source.py in docs/research/prototypes/markdown-compiler reads the heading, the first paragraph,
and the Definitions section of inventory.md, and writes the frontmatter that compile.py reads.
"""

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import jsonschema
import pytest
import yaml
from referencing import Registry, Resource

pytestmark = pytest.mark.repo

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "docs/research/prototypes/markdown-compiler"
RECORD = HERE / "inventory.md"
REL = RECORD.relative_to(ROOT).as_posix()
QUANTITY = "A quantity is a whole number that is 1 or more."


def _load():
    spec = importlib.util.spec_from_file_location("english_source_prototype", HERE / "english_source.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


es = _load()


def _frontmatter(text: str) -> dict:
    return yaml.safe_load(text.split("---\n", 2)[1])


def _derived(text: str) -> dict:
    fm, diags = es.derive(text)
    assert diags == []
    return fm


@pytest.fixture
def copy(tmp_path):
    def make(old: str = "", new: str = "") -> Path:
        text = RECORD.read_text()
        assert old in text
        path = tmp_path / "inventory.md"
        path.write_text(text.replace(old, new, 1))
        return path
    return make


def test_the_derived_frontmatter_equals_the_hand_written_frontmatter_as_of_3da1d74():
    old = subprocess.run(["git", "show", f"3da1d74:{REL}"], cwd=ROOT, capture_output=True, text=True, check=True)
    assert _derived(RECORD.read_text()) == _frontmatter(old.stdout)


def test_the_frontmatter_of_the_record_is_current_and_names_its_generator():
    text = RECORD.read_text()
    assert text.splitlines()[1] == es.MARK
    assert _frontmatter(text) == _derived(text)
    run = subprocess.run([sys.executable, str(HERE / "english_source.py"), str(RECORD), "--check"],
                         check=False, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout


def test_an_english_edit_changes_the_derived_frontmatter():
    text = RECORD.read_text()
    edited = text.replace(QUANTITY, "A quantity is a whole number that is 0 or more.").replace(
        "| insufficient stock | The quantity is more than the available units. |",
        "| insufficient stock | The quantity is more than the available units. |\n| closed shop | The shop is closed. |")
    before, after = _derived(text), _derived(edited)
    assert before["types"]["quantity"]["schema"] == {"type": "integer", "minimum": 1}
    assert after["types"]["quantity"]["schema"] == {"type": "integer", "minimum": 0}
    assert after["errors"]["closed shop"] == "The shop is closed."
    assert "closed shop" not in before["errors"]


def test_a_stale_frontmatter_is_c015_under_check_and_write_makes_it_current(copy, capsys):
    path = copy(QUANTITY, "A quantity is a whole number that is 2 or more.")
    assert es.main([str(path), "--check"]) == 1
    assert "C015" in capsys.readouterr().out
    assert es.main([str(path), "--write"]) == 0
    assert _frontmatter(path.read_text())["types"]["quantity"]["schema"]["minimum"] == 2
    assert es.main([str(path), "--check"]) == 0


def test_compile_fails_on_a_stale_frontmatter_before_it_compiles(copy):
    path = copy(QUANTITY, "A quantity is a whole number that is 2 or more.")
    run = subprocess.run([sys.executable, str(HERE / "compile.py"), str(path)], check=False, capture_output=True, text=True)
    assert run.returncode == 1
    assert "C015" in run.stdout
    assert "errors," not in run.stdout


def _without_mark(text: str) -> str:
    return text.replace(es.HEADER + "\n", "", 1)


def test_the_english_that_adopt_writes_reads_back_to_the_same_frontmatter():
    text = RECORD.read_text()
    bare = "---\n" + _without_mark(text).split("---\n", 2)[1] + "---\n\n# Stub\n\nA stub.\n"
    adopted = es.adopt(bare)
    assert _derived(adopted) == _frontmatter(text)
    assert _frontmatter(adopted) == _frontmatter(text)


def test_the_english_that_adopt_writes_equals_the_english_of_the_record():
    text = RECORD.read_text()
    assert es.adopt(_without_mark(text)) == text


def test_adopt_leaves_a_record_that_has_opted_in_alone(tmp_path, capsys):
    path = tmp_path / "inventory.md"
    path.write_text(RECORD.read_text())
    assert es.main([str(path), "--adopt"]) == 1
    assert "derived already" in capsys.readouterr().out
    assert path.read_text() == RECORD.read_text()


def test_adopt_writes_the_english_of_a_record_with_hand_written_frontmatter(tmp_path):
    path = tmp_path / "inventory.md"
    path.write_text(_without_mark(RECORD.read_text()))
    assert es.main([str(path), "--adopt"]) == 0
    assert path.read_text() == RECORD.read_text()
    assert es.main([str(path), "--check"]) == 0


def test_a_hand_edited_frontmatter_fails_check_and_says_to_edit_the_english(copy, capsys):
    path = copy("name: inventory", "name: stockroom")
    assert es.main([str(path), "--check"]) == 1
    out = capsys.readouterr().out
    assert "C015" in out and "edit the English" in out and "do not edit it" in out


def test_write_replaces_a_hand_edited_frontmatter_with_the_derived_one(copy):
    path = copy("name: inventory", "name: stockroom")
    assert es.main([str(path), "--write"]) == 0
    assert path.read_text() == RECORD.read_text()


PARSE_ERRORS = [
    ("C003", QUANTITY, "A quantity is a number."),
    ("C003", "| supply | action |", "| supply | event |"),
    ("C003", '0 available units of "gadget"', 'some units of "gadget"'),
    ("C003", "The opening stock is", "| Name | Value |\n| --- | --- |\n| shop | open |\n\nThe opening stock is"),
    ("C009", "An allocation has an item and a quantity.", "An allocation has an item and a weight."),
    ("C009", "| a label | nothing | unknown reservation |", "| a label | nothing | missing label |"),
    ("C009", "The state of the module is a stock.", "The state of the module is a shop."),
    ("C012", "| an item | a count | nothing |\n| total", "| an item | nothing | nothing |\n| total"),
    ("C012", "| The state of a reservation. |", "| |"),
    ("C012", ', and no reservations.', "."),
    ("C012", "The state of the module is a stock.\n", ""),
    ("C016", "| a quantity, an item, and a label |", "| a quantity and an item |"),
]


@pytest.mark.parametrize(("code", "old", "new"), PARSE_ERRORS)
def test_each_parse_error_names_its_existing_compiler_code(code, old, new):
    text = RECORD.read_text()
    assert old in text
    fm, diags = es.derive(text.replace(old, new, 1))
    assert fm is None
    assert [d.code for d in diags] == [code]
    existing = set(re.findall(r'"(C0\d\d)"', (HERE / "compile.py").read_text()))
    assert code in existing


def test_a_schema_binding_checks_the_derived_frontmatter():
    config = yaml.safe_load((ROOT / "ubiq.yaml").read_text())
    binding = next(b for b in config["schemas"] if b["schema"] == ".ubiq/schemas/module.yaml")
    assert binding["files"] == [REL] and binding["format"] == "frontmatter"
    docs = {p.name: yaml.safe_load(p.read_text()) for p in (ROOT / ".ubiq/schemas").glob("*.yaml")}
    registry = Registry().with_resources((n, Resource.from_contents(d)) for n, d in docs.items())
    validator = jsonschema.Draft202012Validator(docs["module.yaml"], registry=registry)
    fm = _derived(RECORD.read_text())
    validator.validate(fm)
    fm["functions"]["supply"]["result"] = "count"
    assert not validator.is_valid(fm)


def test_a_pre_commit_hook_writes_the_frontmatter_before_ubiq_check():
    config = yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text())
    hooks = [hook for repo in config["repos"] if repo["repo"] == "local" for hook in repo["hooks"]]
    order = [hook["id"] for hook in hooks]
    hook = hooks[order.index("english-source")]
    assert hook["entry"].endswith("english_source.py --write") and hook["args"] == [REL]
    assert re.search(hook["files"], REL)
    assert order.index("english-source") < order.index("ubiq-check")
