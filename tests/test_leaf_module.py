"""The shared leaf types sit in `ubiq.base`, so no module imports them inside a function."""

import ast
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "ubiq"
LEAF = {"LoadError", "Diagnostic", "FRONTMATTER_RE", "load_vocabulary_yaml", "load_typed_yaml", "presets"}


def test_the_leaf_module_imports_only_kinds():
    code = ("import sys, ubiq.base; "
            "print(sorted(m for m in sys.modules if m.startswith('ubiq.') and m != 'ubiq.base'))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert eval(out) == ["ubiq.kinds"]


def test_no_leaf_symbol_is_imported_inside_a_function():
    late = []
    for path in sorted(SRC.rglob("*.py")):
        for func in ast.walk(ast.parse(path.read_text())):
            if isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for node in ast.walk(func):
                    if isinstance(node, ast.ImportFrom) and LEAF & {a.name for a in node.names}:
                        late.append(f"{path.name}:{node.lineno}")
    assert not late


def test_each_leaf_symbol_has_one_home():
    from ubiq import base
    assert {"LoadError", "Diagnostic", "FRONTMATTER_RE", "load_vocabulary_yaml", "load_typed_yaml"} <= vars(base).keys()
