"""The assumption report of the Markdown compiler prototype (decision 0047).

The prototype lives under docs/research/prototypes/markdown-compiler. It is throwaway research
code, not part of the ubiq package; these tests keep its trusted-base page and its assumption
report honest against the compiler that they describe.
"""

import ast
import re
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
