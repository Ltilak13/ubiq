"""Step definitions for the feature scenarios in src/ubiq/features/*.feature.

A feature record with `scenario: true` ships only when every scenario tagged with
its name passes on main (docs/github-sync.md). The sync runner collects
tests/scenarios, so these bindings are what make those scenarios run. Each phrase
is one literal pattern on one function (decision 0002).
"""

import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("pytest_bdd")  # the minimum-dependency and wheel jobs install pytest only

from pytest_bdd import scenarios, then, when

from ubiq.cli import main

ROOT = Path(__file__).resolve().parents[2]
FEATURES = ROOT / "src" / "ubiq" / "features"
scenarios(*sorted(str(p) for p in FEATURES.glob("*.feature")))


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def found():
    return {}


# -- mermaid-accessibility ----------------------------------------------------------------

@when('I scan every Markdown file for Mermaid blocks, including "ubiq:graph" blocks')
def scan_mermaid_blocks(found):
    scanner = _load("mermaid_accessibility_scanner", ROOT / "tests" / "test_mermaid_accessibility.py")
    blocks = [(path, line, body) for path in scanner._markdown_files()
              for line, body in scanner.mermaid_blocks(path.read_text(encoding="utf-8"))]
    assert blocks
    found["problems"] = [f"{path.relative_to(ROOT)}:{line}: missing {key}"
                         for path, line, body in blocks for key in scanner.missing_lines(body)]


@then('each has "accTitle" and "accDescr"')
def each_block_is_accessible(found):
    assert found["problems"] == [], "\n".join(found["problems"])


@when('I run "ubiq graph --format mermaid"')
def run_graph(found, capsys):
    assert main(["graph", "--format", "mermaid", "--root", str(ROOT)]) == 0
    found["lines"] = capsys.readouterr().out.splitlines()


@then('the lines after "flowchart LR" are "accTitle" and "accDescr"')
def graph_is_accessible(found):
    first, title, description = found["lines"][:3]
    assert first == "flowchart LR"
    assert title.strip().startswith("accTitle:") and title.split(":", 1)[1].strip()
    assert description.strip().startswith("accDescr") and description.split("accDescr", 1)[1].strip(" :{")


@when("I regenerate the dogfood diagrams twice")
def regenerate_twice(found):
    from ubiq import record_maps
    from ubiq.build import build

    found["runs"] = [[(c.name, c.expected()) for c in record_maps.candidates(build(ROOT))[0] if c.blocks]
                     for _ in range(2)]


@then("both outputs are identical")
def regeneration_is_deterministic(found):
    first, second = found["runs"]
    assert first and first == second
