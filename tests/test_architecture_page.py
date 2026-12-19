"""docs/architecture.md says how the code is laid out, and its package list follows the packages."""

import ast
import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "docs/architecture.md"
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


def _repository(root, packages):
    generator = _generator()
    _write(root / "src/ubiq/__init__.py", "")
    _write(root / "src/ubiq/config.py", "")
    for name, doc in packages.items():
        _write(root / f"src/ubiq/{name}/__init__.py", f'"""{doc}"""\n')
    _write(root / generator.DOC, f"# Map\n\n{generator.BEGIN}\n{generator.END}\n")
    _write(root / generator.ARCHITECTURE, f"# Page\n\n{generator.PACKAGES_BEGIN}\n{generator.PACKAGES_END}\n")
    return generator


@pytest.mark.repo
def test_the_page_lists_each_package_of_ubiq_with_its_docstring():
    page = PAGE.read_text(encoding="utf-8")
    listed = re.findall(r"^- \[`(\w+)`\]\(\.\./src/ubiq/\1\): (.+)$", page, re.MULTILINE)
    packages = {}
    for init in (ROOT / "src/ubiq").glob("*/__init__.py"):
        doc = ast.get_docstring(ast.parse(init.read_text(encoding="utf-8")))
        packages[init.parent.name] = " ".join(doc.split())
    assert packages
    assert dict(listed) == packages


def test_a_package_that_the_page_lacks_fails_the_check_until_the_page_is_rewritten(tmp_path):
    generator = _repository(tmp_path, {"tracking": "Mirror records."})
    assert generator.main([], tmp_path) == 0
    assert generator.main(["--check"], tmp_path) == 0
    page = tmp_path / generator.ARCHITECTURE
    assert "- [`tracking`](../src/ubiq/tracking): Mirror records." in page.read_text(encoding="utf-8")

    _write(tmp_path / "src/ubiq/checked/__init__.py", '"""Check what authors wrote."""\n')
    assert generator.main(["--check"], tmp_path) == 1
    assert "checked" not in page.read_text(encoding="utf-8")
    assert generator.main([], tmp_path) == 0
    assert "- [`checked`](../src/ubiq/checked): Check what authors wrote." in page.read_text(encoding="utf-8")
    assert generator.main(["--check"], tmp_path) == 0


def test_a_package_without_a_docstring_fails_the_check(tmp_path):
    generator = _repository(tmp_path, {})
    _write(tmp_path / "src/ubiq/bare/__init__.py", "")
    assert generator.main(["--check"], tmp_path) == 1


@pytest.mark.repo
def test_every_module_the_page_names_exists_and_ubiq_yaml_scans_the_page():
    page = PAGE.read_text(encoding="utf-8")
    targets = set(re.findall(r"\]\((\.\./(?:src|scripts)/[^)#]+)\)", page))
    assert {"../src/ubiq/config.py", "../src/ubiq/build.py", "../src/ubiq/index.py"} <= targets
    assert [t for t in sorted(targets) if not (PAGE.parent / t).exists()] == []
    config = (ROOT / "ubiq.yaml").read_text(encoding="utf-8")
    assert '"docs/**/*.md"' in config


@pytest.mark.repo
def test_agents_md_routes_to_the_architecture_page():
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "[Architecture](docs/architecture.md)" in agents
    assert "[Architecture](docs/architecture.md)" in (ROOT / "README.md").read_text(encoding="utf-8")
