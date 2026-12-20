"""The assumption report of the Markdown compiler prototype (decision 0047).

The prototype lives under docs/research/prototypes/markdown-compiler. It is throwaway research
code, not part of the ubiq package; these tests keep its trusted-base page and its assumption
report honest against the compiler that they describe.
"""

import ast
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

PROTOTYPE = Path(__file__).resolve().parents[1] / "docs/research/prototypes/markdown-compiler"
TRUSTED_BASE = PROTOTYPE / "trusted-base.md"


def _third_party_imports(path: Path) -> set[str]:
    """Each top-level module that a Python file imports and the standard library does not hold."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    return {n for n in names if n not in sys.stdlib_module_names and n != "__future__"}


def _named_modules(page: str) -> set[str]:
    """Each name in backticks in the Module column of a table on the page."""
    named: set[str] = set()
    for line in page.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 3:
            named.update(re.findall(r"`([^`]+)`", cells[1]))
    return named


@pytest.mark.repo
def test_the_trusted_base_names_each_third_party_module_that_the_compiler_imports():
    imported = _third_party_imports(PROTOTYPE / "compile.py")
    assert imported, "compile.py imports no third-party module, so the test reads the wrong file"
    assert imported <= _named_modules(TRUSTED_BASE.read_text())


@pytest.mark.repo
def test_the_trusted_base_names_the_emitter_of_each_generated_file():
    named = _named_modules(TRUSTED_BASE.read_text())
    emitters = {".feature": "feature", ".schema.json": "json_schema", ".symbols.json": "symbols",
                "_model.py": "python", ".lean": "lean"}
    for generated in (PROTOTYPE / "generated").iterdir():
        [emitter] = [e for suffix, e in emitters.items() if generated.name.endswith(suffix)]
        assert f"Module.{emitter}" in named, generated.name


def test_a_page_that_omits_an_imported_module_is_caught(tmp_path):
    source = tmp_path / "c.py"
    source.write_text("import json\nimport yaml\nfrom lark import Lark\nfrom . import sibling\n")
    page = "| Part | Module | Bug |\n| --- | --- | --- |\n| Parser | `yaml` (PyYAML) | x |\n"
    assert _third_party_imports(source) == {"yaml", "lark"}
    assert not _third_party_imports(source) <= _named_modules(page)


FIXTURE = Path(__file__).resolve().parent / "fixtures/assumption-report/inventory.md"


def _assumptions():
    name = "assumption_report_prototype"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, PROTOTYPE / "assumptions.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


@pytest.mark.repo
def test_a_bound_function_is_listed_with_its_contract_taken_as_given():
    [adapter] = _assumptions().report(FIXTURE)["adapters"]
    assert adapter["function"] == "ship" and adapter["taken_as_given"] is True
    assert adapter["params"] == {"label": "label"} and adapter["result"] == "stock"
    assert adapter["errors"] == ["unknown reservation"]
    assert adapter["requires"] == ["A reservation has the label."]
    assert adapter["ensures"] == ["The total units of each item do not change."]
    assert FIXTURE.read_text().splitlines()[adapter["line"] - 1].strip() == "ship:"


@pytest.mark.repo
def test_an_adapter_names_the_scenarios_that_call_it_and_the_rules_over_every_action():
    [adapter] = _assumptions().report(FIXTURE)["adapters"]
    assert adapter["used_by_scenarios"] == ["Ship a reservation"]
    assert "When an action fails, the stock does not change." in adapter["used_by_rules"]
    assert "When you release the same label again, the stock does not change." not in adapter["used_by_rules"]


@pytest.mark.repo
def test_a_procedure_that_may_not_end_is_listed_with_no_termination_proof():
    [entry] = _assumptions().report(FIXTURE)["may_not_end"]
    lines = FIXTURE.read_text().splitlines()
    assert entry["procedure"] == "restock" and entry["termination_proof"] is False
    assert lines[entry["line"] - 1] == "This procedure may not end."
    assert lines[entry["heading_line"] - 1] == "### restock"
    assert entry["checked_by_scenarios"] == ["Restock an item"]


@pytest.mark.repo
def test_the_search_does_not_run_an_adapter_and_each_rule_says_so():
    check = _assumptions().report(FIXTURE)["bounded_check"]
    assert "ship" not in check["actions"] and "restock" in check["actions"]
    by_rule = {r["rule"]: r["not_explored"] for r in check["rules"]}
    assert by_rule["The available units of an item are never negative."] == ["ship"]
    assert by_rule["When you reserve or release, the total units of each item do not change."] == []


@pytest.mark.repo
def test_the_bounded_check_reports_the_depth_and_cases_that_compile_py_explores():
    """The report's bound is the bound of the real search, read from `compile.py --run`."""
    example = PROTOTYPE / "inventory.md"
    run = subprocess.run([sys.executable, str(PROTOTYPE / "compile.py"), str(example), "--run", "--depth", "2"],
                         capture_output=True, text=True, check=True)
    [(cases, depth)] = re.findall(r"(\d+) actions per stock, depth (\d+)", run.stdout)
    check = _assumptions().report(example, depth=2)["bounded_check"]
    assert (check["cases_per_state"], check["depth"]) == (int(cases), int(depth))
    assert {r["kind"] for r in check["rules"]} == {"by-type", "idempotent", "conserve"}


@pytest.mark.repo
def test_the_worked_example_assumes_no_adapter_and_no_procedure_that_may_not_end():
    out = _assumptions().report(PROTOTYPE / "inventory.md")
    assert (out["adapters"], out["may_not_end"], out["diagnostics"]) == ([], [], [])


@pytest.mark.repo
def test_a_function_without_a_procedure_that_is_not_bound_is_still_an_error(tmp_path):
    record = tmp_path / "inventory.md"
    record.write_text(FIXTURE.read_text().replace("    form: bound\n", ""))
    out = _assumptions().report(record)
    assert out["adapters"] == []
    assert [d["code"] for d in out["diagnostics"] if not d["warning"]] == ["C016"]


@pytest.mark.repo
def test_the_command_writes_the_report_as_json():
    run = subprocess.run([sys.executable, str(PROTOTYPE / "assumptions.py"), str(FIXTURE)],
                         capture_output=True, text=True, check=True)
    out = json.loads(run.stdout)
    assert out["module"] == "inventory" and out["bounded_check"]["depth"] == 3
