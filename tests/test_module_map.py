"""The module map in docs/module-map.md stays in sync with the imports in src/ubiq."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/module_map.py"


def _generator():
    spec = importlib.util.spec_from_file_location("module_map", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _package(root, modules):
    for name, text in modules.items():
        _write(root / "src/ubiq" / f"{name}.py", text)
    _write(root / "src/ubiq/__init__.py", "")


@pytest.mark.repo
def test_the_committed_module_map_matches_the_imports():
    result = subprocess.run([sys.executable, str(SCRIPT), "--check"], cwd=ROOT,
                            capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_new_import_makes_the_map_stale_until_it_is_regenerated(tmp_path):
    generator = _generator()
    _package(tmp_path, {"config": "", "build": "from .config import Config\n"})
    _write(tmp_path / generator.DOC, f"# Map\n\n{generator.BEGIN}\n{generator.END}\n")
    assert generator.main([], tmp_path) == 0
    assert generator.main(["--check"], tmp_path) == 0

    _write(tmp_path / "src/ubiq/records.py", "")
    _write(tmp_path / "src/ubiq/build.py", "from .config import Config\nfrom . import records\n")
    before = (tmp_path / generator.DOC).read_text(encoding="utf-8")
    assert generator.main(["--check"], tmp_path) == 1
    assert (tmp_path / generator.DOC).read_text(encoding="utf-8") == before
    assert generator.main([], tmp_path) == 0
    assert "m_build --> m_records" in (tmp_path / generator.DOC).read_text(encoding="utf-8")
    assert generator.main(["--check"], tmp_path) == 0


def test_imports_are_drawn_by_when_they_run(tmp_path):
    generator = _generator()
    _package(tmp_path, {
        "a": "from typing import TYPE_CHECKING\nfrom . import b\nif TYPE_CHECKING:\n    from .d import X\n"
             "def f():\n    from .c import Y\n",
        "b": "from .c import Z\n",
        "c": "def g():\n    from .a import f\n",
        "d": "",
    })
    lines = generator.diagram(generator.read_imports(tmp_path / "src/ubiq"))
    edges = [line.strip() for line in lines if "->" in line]
    # a imports c through b, so neither the call-time import of c nor a direct arrow is drawn.
    assert edges == ["m_a --> m_b", "m_b --> m_c", "m_c -.-> m_a"]
    assert "These modules import no other ubiq module: d." in "\n".join(lines)


def test_a_module_in_a_package_is_drawn_by_its_dotted_name_inside_its_package(tmp_path):
    generator = _generator()
    _package(tmp_path, {
        "cli": "from .pkg.b import X\n",
        "base": "",
        "pkg/__init__": "",
        "pkg/a": "from .. import base\n",
        "pkg/b": "from . import a\n",
    })
    lines = generator.diagram(generator.read_imports(tmp_path / "src/ubiq"))
    assert [line.strip() for line in lines if "->" in line] == [
        "m_cli --> m_pkg_b", "m_pkg_a --> m_base", "m_pkg_b --> m_pkg_a"]
    assert "\n".join(lines).count('subgraph pkg\n    m_pkg_a["pkg.a"]\n    m_pkg_b["pkg.b"]\n  end') == 1


def test_a_load_time_import_cycle_is_an_error_naming_its_modules(tmp_path):
    generator = _generator()
    _package(tmp_path, {"a": "from . import b\n", "b": "from .a import x\n"})
    with pytest.raises(ValueError, match="cycle through a, b"):
        generator.diagram(generator.read_imports(tmp_path / "src/ubiq"))


# The lazy imports that stay: each breaks an import cycle, or defers gherkin (about 80 ms).
CYCLE_BREAKING = {
    ("records", "markdown"), ("reference_blocks", "cli"), ("schemas", "index"),
}
DEFERS_GHERKIN = {
    ("build", "adoption"), ("build", "scenarios"), ("cli", "adoption"), ("cli", "breakage"),
    ("cli", "feature_impact"), ("cli", "scenarios"),
    ("tracking.ready", "scenarios"), ("tracking.sync", "scenarios"),
}


def test_only_cycle_breaking_or_gherkin_deferring_imports_are_lazy():
    lazy = set(_generator().read_imports(ROOT / "src/ubiq").lazy)
    assert lazy - CYCLE_BREAKING - DEFERS_GHERKIN == set()
    assert CYCLE_BREAKING <= lazy, "a listed cycle-breaking import is no longer lazy: drop it from the list"


def test_no_stdlib_import_sits_inside_a_function():
    import ast
    found = []
    for path in sorted((ROOT / "src/ubiq").rglob("*.py")):
        for func in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
                found += [f"{path.name}:{n.lineno}" for n in ast.walk(func)
                          if isinstance(n, ast.Import)]
    assert found == []
