"""Release adoption derives from complete, successful scenario results."""
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

from ubiq.build import build
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.records import parse_frontmatter
from ubiq.scenarios import parse

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_self_adoption", ROOT / "scripts/check_self_adoption.py")
assert spec and spec.loader
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


@pytest.fixture
def adoption_input(tmp_path):
    shutil.copytree(ROOT / "src/ubiq/features", tmp_path / "src/ubiq/features")
    goal = tmp_path / "docs/goals/self-adoption-goal.md"
    goal.parent.mkdir(parents=True)
    shutil.copy(ROOT / "docs/goals/self-adoption-goal.md", goal)
    feature = goal.with_suffix(".feature")
    shutil.copy(ROOT / "docs/goals/self-adoption-goal.feature", feature)
    results = tmp_path / "results.json"
    cases = parse(feature.read_text())
    data = {"version": 1, "results": [
        {"feature": str(feature), "scenario": case.name, "line": case.line, "example": {}, "labels": case.labels, "outcome": "passed"}
        for case in cases
    ]}
    results.write_text(json.dumps(data))
    return tmp_path, goal, results, data


def test_report_rejects_missing_skipped_duplicate_and_recipe(adoption_input):
    root, _, results, data = adoption_input
    rows, errors = checker.report(root, results, True)
    assert rows and not errors
    data["results"][0]["outcome"] = "skipped"
    data["results"].pop(1)
    data["results"].append(data["results"][-1])
    results.write_text(json.dumps(data))
    _, errors = checker.report(root, results, False)
    assert any("did not pass" in error for error in errors)
    assert sum("missing or duplicated" in error for error in errors) == 2
    assert any("recipe has not passed" in error for error in errors)


def test_report_rejects_missing_feature_criterion(adoption_input):
    root, goal, results, _ = adoption_input
    text = goal.read_text().replace("    adopts: catalogs", "    adopts: nonexistent")
    assert text != goal.read_text()
    goal.write_text(text)
    _, errors = checker.report(root, results, True)
    assert "missing criterion: catalogs" in errors
    assert "unknown or unshipped criterion: nonexistent" in errors


@pytest.mark.repo
def test_removing_real_field_links_breaks_adoption_proof(tmp_path):
    # Keep the criteria unchanged while removing a real use from a checkout copy.
    shutil.copytree(ROOT, tmp_path, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns(".git", ".venv", "__pycache__", "fixtures", ".agents"))
    path = tmp_path / "docs/features.md"
    text = path.read_text().replace("#summary)", "#removed)")
    assert text != path.read_text()
    path.write_text(text)
    built = build(tmp_path)
    assert not any(r.kind == "value" and r.readme_entry and r.field == "summary"
                   and r.resolve(built.glossary) for r in built.refs)
    assert parse_frontmatter(tmp_path / "docs/goals/self-adoption-goal.md", False, index=Index(load_config(tmp_path)))[0]["criteria"]


@pytest.mark.repo
def test_every_shipped_feature_has_one_real_criterion():
    criteria, errors = checker.inventory(ROOT)
    assert criteria and not errors, "\n".join(errors)


def test_missing_relation_is_reported_once(adoption_input):
    root, goal, results, _ = adoption_input
    goal.write_text(goal.read_text().replace("    adopts: catalogs\n", ""))
    _, errors = checker.report(root, results, True)
    assert errors.count("AC1: missing feature relation") == 1
    assert "missing criterion: catalogs" in errors


def test_duplicate_criterion_yaml_is_rejected(adoption_input):
    root, goal, _, _ = adoption_input
    goal.write_text(goal.read_text().replace("  AC2:\n", "  AC1:\n", 1))
    with pytest.raises(ValueError):
        checker.inventory(root)


@pytest.mark.repo
@pytest.mark.parametrize(("receipt_bytes", "expected"), [
    (None, 1), (b"", 1), (b"failed\n", 1), (b"passed\n", 0),
])
def test_report_requires_the_recipes_success_receipt(adoption_input, monkeypatch, capsys,
                                                    receipt_bytes, expected):
    root, _, results, _ = adoption_input
    receipt = root / "recipe-receipt"
    if receipt_bytes is not None:
        receipt.write_bytes(receipt_bytes)
    monkeypatch.setattr(checker, "ROOT", root)
    monkeypatch.setattr(checker, "GOAL", root / "docs/goals/self-adoption-goal.md")
    monkeypatch.setattr(sys, "argv", ["check_self_adoption", str(results), "--recipe-receipt", str(receipt)])
    assert checker.main() == expected
    report = json.loads(capsys.readouterr().out)
    assert ("no-code recipe has not passed" in report["errors"]) == bool(expected)


@pytest.mark.parametrize("payload", [{"version": 1, "results": {}}, {"version": 1, "results": [{}]},
                                     {"version": 1, "results": [3]}, {"version": 1, "results": [], "checks": {}}])
def test_adoption_reports_a_malformed_results_file_without_a_traceback(adoption_input, payload, capsys):
    from ubiq import cli
    root, _, results, _ = adoption_input
    (root / "ubiq.yaml").write_text("adoption:\n  goal: docs/goals/self-adoption-goal.md\n")
    results.write_text(json.dumps(payload))
    assert cli.main(["adoption", "--root", str(root), "--results", str(results)]) == 2
    assert "adoption unavailable" in capsys.readouterr().err
