"""Dead and stale code fails a test: whitelist entries, step definitions, and the code table."""
from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

import ubiq.check

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.repo


def test_each_vulture_whitelist_entry_names_a_name_vulture_reports():
    """An entry vulture does not report without it keeps a name alive that needs no entry, or one that is gone."""
    pytest.importorskip("vulture")
    done = subprocess.run([sys.executable, "-m", "vulture", "src/ubiq", "--min-confidence", "60",
                           "--ignore-names", "pytest_*"], cwd=ROOT, capture_output=True, text=True, check=False)
    reported = set(re.findall(r"unused \w+ '(\w+)'", done.stdout))
    entries = [node.value for node in ast.parse((ROOT / "vulture_whitelist.py").read_text()).body
               if isinstance(node, ast.Expr)]
    listed = {name.id for entry in entries
              for name in (entry.elts if isinstance(entry, ast.Tuple) else [entry]) if isinstance(name, ast.Name)}
    assert listed - reported == set()


def _pattern(definition: ast.expr) -> re.Pattern[str] | None:
    """The step text a `@given`, `@when`, or `@then` argument matches, as a regex over feature lines."""
    if isinstance(definition, ast.Constant) and isinstance(definition.value, str):
        return re.compile(re.escape(definition.value))
    if (isinstance(definition, ast.Call) and isinstance(definition.func, ast.Attribute)
            and definition.func.attr == "parse" and isinstance(definition.args[0], ast.Constant)):
        parts = re.split(r"\{[^}]*\}", definition.args[0].value)
        return re.compile(".+?".join(re.escape(part) for part in parts))
    return None


def test_every_scenario_step_definition_matches_a_feature_step():
    """A step definition that no feature file uses is dead code that still reads as coverage."""
    steps = {match.group(1).strip()
             for feature in ROOT.glob("**/*.feature") if ".venv" not in feature.parts
             for line in feature.read_text(encoding="utf-8").splitlines()
             if (match := re.match(r"\s*(?:Given|When|Then|And|But|\*)\s+(.*)$", line))}
    unused = []
    for module in sorted((ROOT / "tests/scenarios").glob("test_*.py")):
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.FunctionDef):
                continue
            for decorator in node.decorator_list:
                if not (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Name)
                        and decorator.func.id in ("given", "when", "then")):
                    continue
                pattern = _pattern(decorator.args[0])
                assert pattern is not None, f"{module.name}:{node.lineno}: unread step definition"
                if not any(pattern.fullmatch(step) for step in steps):
                    unused.append(f"{module.name}:{node.lineno}: {pattern.pattern}")
    assert unused == []


def test_the_check_docstring_names_every_diagnostic_code_the_code_emits():
    """The code table at the top of check.py is a reader's index of the codes; one it omits is stale."""
    listed = set(re.findall(r"^\s+([EW]\d{3})\b", ubiq.check.__doc__ or "", re.MULTILINE))
    emitted = {code for path in (ROOT / "src/ubiq").glob("*.py")
               for code in re.findall(r"""["']([EW]\d{3})["']""", path.read_text(encoding="utf-8"))}
    assert emitted - listed == set()
